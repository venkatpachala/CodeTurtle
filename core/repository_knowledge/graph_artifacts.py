"""Snapshot-bound Graphify context artifacts. Hashes authenticate bytes, not semantics."""
from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import ast
import importlib.metadata
import json
import os
from pathlib import Path, PurePosixPath
import stat
import tempfile
import time

from core.input.snapshot import InputError, source_deadline
from .graph_diagnostics import note

VERSION = '0.9.50'
UPSTREAM = '43d54acbfa9e731f7a592bb582c1f4b9d48ed73e'
SCHEMA = 'graphify-context-1'
PINS = {
    'extract.py': 'f631577b92acc83f15eb91f06ca6c09e1f2f6409cd9214e162655bd0e7eb57b6',
    'build.py': '35a50348920df64acd468164e2ef6790eb7603353c64553848b912b6c56da74f',
    'ids.py': 'd9befd67479a2e484e0fdb884cdbfd77ee0c96487970196abda68751d4e69e4e',
    'serve.py': '830df558a4b6843c9ad7a253cde3431379e1ecebb280a8028ba2bd3da3d56e54',
    'cli.py': '9b57a75d056acc509a51fe20bf508b6b8c4bd0f1469f835e75b0744627a721c6',
    'cache.py': '8576f46c7f647b2d390f1e9a9d2bda732e68cb3768a3ded216d0180869b025d2',
    'extractors/engine.py': 'bd689ace3cdcb7bf8ec2473d62d805e95b864c5e0cce6c405b9606d145f0e128',
    'symbol_resolution.py': '2430b652840912a77f9a1a234fa27e6a51a269bc43f810c8574ea826ed1d27fb',
}


class GraphUnavailable(ValueError):
    """Optional context is unavailable; callers retain lexical fallback."""


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()


def digest(value):
    return hashlib.sha256(encode(value)).hexdigest()


def check_deadline(deadline):
    if deadline is not None and time.monotonic() >= deadline:
        raise GraphUnavailable('retrieval_deadline')


def inventory_paths(provider, snapshot, side):
    inventory = getattr(provider, 'context_paths', None)
    if inventory is not None:
        if side != 'head':
            raise GraphUnavailable('side_inventory_unavailable')
        return inventory(snapshot)
    return provider.paths(snapshot, side)


def relative_path(value):
    if not isinstance(value, str) or not value or '\\' in value or '\x00' in value:
        raise GraphUnavailable('invalid_graph_path')
    path = PurePosixPath(value)
    if path.is_absolute() or '..' in path.parts or path.as_posix() != value or ':' in value:
        raise GraphUnavailable('invalid_graph_path')
    return value


def _trusted_file(info):
    return (stat.S_ISREG(info.st_mode) and info.st_uid in {0, os.geteuid()}
            and not info.st_mode & 0o022 and info.st_nlink == 1)


def bounded_file(path, limit, *, cache=False):
    """Nonblocking/no-follow regular-file read, including corrupt FIFO/symlink caches."""
    try:
        flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK
    except AttributeError as exc:
        raise GraphUnavailable('cache_platform_unavailable') from exc
    fd = os.open(path, flags)
    with os.fdopen(fd, 'rb') as stream:
        info = os.fstat(stream.fileno())
        if cache and not _trusted_file(info):
            raise GraphUnavailable('invalid_cache_root')
        if not stat.S_ISREG(info.st_mode) or info.st_size > limit:
            raise GraphUnavailable('artifact_size_or_type')
        result = stream.read(limit + 1)
        if len(result) > limit:
            raise GraphUnavailable('artifact_size_or_type')
        return result


def installed_identity():
    """Read package metadata/source only; never import Graphify on the review host."""
    try:
        dist = importlib.metadata.distribution('graphifyy')
        if dist.version != VERSION:
            raise GraphUnavailable('unqualified_provider_version')
        for name, expected in PINS.items():
            if hashlib.sha256(bounded_file(dist.locate_file('graphify/' + name), 2_000_000)).hexdigest() != expected:
                raise GraphUnavailable('provider_source_drift')
        records = sorted((d.metadata['Name'], d.version, hashlib.sha256((d.read_text('RECORD') or '').encode()).hexdigest())
                         for d in importlib.metadata.distributions())
    except (OSError, importlib.metadata.PackageNotFoundError) as exc:
        raise GraphUnavailable('provider_unavailable') from exc
    return {'version': VERSION, 'upstream': UPSTREAM, 'source_hash': digest(PINS), 'dependencies_hash': digest(records)}


@dataclass(frozen=True)
class GraphLimits:
    max_files: int = 200
    max_source_bytes: int = 2_000_000
    max_artifact_bytes: int = 8_000_000
    max_nodes: int = 20_000
    max_edges: int = 50_000

    def __post_init__(self):
        if any(type(x) is not int or x <= 0 for x in asdict(self).values()):
            raise ValueError('positive graph limits required')
        if self.max_source_bytes > 2_000_000 or self.max_files > 200 or self.max_artifact_bytes > 8_000_000 or self.max_nodes > 20_000 or self.max_edges > 50_000:
            raise ValueError('graph limits exceed qualified profile')


@dataclass(frozen=True)
class GraphArtifact:
    manifest_json: bytes
    raw_json: bytes
    source_bodies: tuple[tuple[str, bytes], ...] = ()

    @property
    def manifest(self):
        return json.loads(self.manifest_json)

    @property
    def raw(self):
        return json.loads(self.raw_json)

    @property
    def id(self):
        return digest(self.manifest)


class SnapshotGraphStore:
    """Explicit build; read-only review-time load. No implicit indexing or mutable tree."""
    def __init__(self, root, *, limits=None, identity=None):
        self.root = Path(root)
        self.limits = limits or GraphLimits()
        self.identity = identity if identity is not None else installed_identity()
        if self.identity.get('version') != VERSION or self.identity.get('upstream') != UPSTREAM or self.identity.get('source_hash') != digest(PINS):
            raise GraphUnavailable('unqualified_provider_identity')

    def _trusted_root(self, provider):
        # The configured cache must be private to the runtime, outside target control.
        root = self.root.absolute()
        target = getattr(provider, 'root', None)
        if (root.resolve() != root or (target and root.is_relative_to(Path(target).resolve()))):
            raise GraphUnavailable('invalid_cache_root')
        for parent in (root, *root.parents):
            if not parent.exists():
                continue
            info = parent.lstat()
            if (not stat.S_ISDIR(info.st_mode) or info.st_uid not in {0, os.geteuid()}
                    or (info.st_mode & 0o022 and (parent == root or not info.st_mode & stat.S_ISVTX))):
                raise GraphUnavailable('invalid_cache_root')

    def _projection(self, provider, snapshot, side, deadline=None):
        note(substage='projection', provider_id=digest(self.identity))
        deadline = deadline if deadline is not None else time.monotonic() + 30
        with source_deadline(deadline):
            try:
                result = self._project_sources(provider, snapshot, side, deadline)
            except InputError as exc:
                if time.monotonic() >= deadline:
                    raise GraphUnavailable('retrieval_deadline') from exc
                raise GraphUnavailable('source_inventory_unavailable') from exc
            check_deadline(deadline)
            return result

    def _project_sources(self, provider, snapshot, side, deadline):
        check_deadline(deadline)
        if side not in {'base', 'head'}:
            raise GraphUnavailable('invalid_side')
        files, bodies, omissions, used = [], {}, [], 0
        # Inventory is bounded by the existing immutable provider before selection.
        paths = inventory_paths(provider, snapshot, side)
        skip = {'.git', '.venv', 'node_modules', 'dist', 'build', '__pycache__'}
        paths = set(paths)
        inventory = provider.change_inventory(snapshot) if hasattr(provider, 'change_inventory') else ()
        changed = {entry.get(key) for entry in inventory for key in ('path', 'old_path', 'new_path')} & paths
        parents = {str(PurePosixPath(path).parent) for path in changed}
        dependencies = set()
        cached = {}
        cached_bytes = 0
        # Import syntax only chooses files for indexing; it does not resolve calls.
        for path in sorted(changed):
            check_deadline(deadline)
            if (not path.endswith('.py') or skip.intersection(PurePosixPath(path).parts)
                    or any(p.lower().startswith(('.env', 'secret', 'credential')) for p in PurePosixPath(path).parts)):
                continue
            if len(cached) >= min(self.limits.max_files, getattr(provider, 'context_file_limit', self.limits.max_files)) or cached_bytes >= self.limits.max_source_bytes:
                break
            try:
                source = provider.read(snapshot, path, side)
                check_deadline(deadline)
                if source.path != path or source.snapshot_id != snapshot.id or source.side != side or source.revision_sha != snapshot.revision(side):
                    raise GraphUnavailable('source_identity')
                if hashlib.sha256(source.content).hexdigest() != source.content_sha256:
                    raise GraphUnavailable('source_hash')
                if cached_bytes + len(source.content) > self.limits.max_source_bytes:
                    continue
                cached[path] = source
                cached_bytes += len(source.content)
                tree = ast.parse(source.content.decode('utf-8'))
                for node in ast.walk(tree):
                    check_deadline(deadline)
                    if isinstance(node, ast.Import):
                        modules = [a.name for a in node.names]
                    elif isinstance(node, ast.ImportFrom):
                        prefix = path.split('/')[:-1]
                        if node.level:
                            prefix = prefix[:len(prefix) - node.level + 1]
                            module = '.'.join(prefix + ([node.module] if node.module else []))
                        else:
                            module = node.module or ''
                        modules = [module] + [module + '.' + a.name for a in node.names]
                    else:
                        continue
                    for module in modules:
                        name = module.replace('.', '/')
                        dependencies.update({name + '.py', name + '/__init__.py'} & paths)
            except (InputError, UnicodeError, SyntaxError, RecursionError):
                continue
        # Give reverse imports a chance even when alphabetical ordering would
        # exclude every consumer. Only inspect a bounded extra prefix of candidates.
        consumers = set()
        stems = {PurePosixPath(p).stem for p in changed if p.endswith('.py')}
        def affinity(path):
            stem = PurePosixPath(path).stem
            return (not any(s in stem.split('_') or s == stem.removeprefix('test_')
                            for s in stems), path)
        if len(paths) > self.limits.max_files:
            from core.input.impact import context_path
            scan = sorted((p for p in paths - changed - dependencies
                           if p.endswith('.py') and context_path(p)), key=affinity)
            scanned = 0
            for path in scan[:min(64, self.limits.max_files)]:
                check_deadline(deadline)
                if scanned >= self.limits.max_source_bytes:
                    break
                try:
                    source = provider.read(snapshot, path, side)
                    scanned += len(source.content)
                    if scanned > self.limits.max_source_bytes:
                        break
                    tree = ast.parse(source.content)
                    if any(isinstance(n, ast.ImportFrom) and (n.module or '').split('.')[-1] in stems
                           or isinstance(n, ast.Import) and any(a.name.split('.')[-1] in stems for a in n.names)
                           for n in tree.body):
                        consumers.add(path)
                        cached[path] = source
                except (InputError, UnicodeError, SyntaxError, RecursionError, ValueError):
                    continue

        def priority(path):
            if path in changed:return (0, path)
            if path in dependencies:return (1, path)
            if path in consumers:return (2, path)
            if not affinity(path)[0]:return (3, path)
            if str(PurePosixPath(path).parent) in parents:return (4, path)
            return (6 if {'vendor', '_vendor'}.intersection(PurePosixPath(path).parts) else 5, path)
        for path in sorted(paths, key=priority):
            check_deadline(deadline)
            relative_path(path)
            if not path.endswith('.py') or skip.intersection(PurePosixPath(path).parts):
                continue
            if any(p.lower().startswith(('.env', 'secret', 'credential')) for p in PurePosixPath(path).parts):
                omissions.append({'path':path, 'reason':'source_policy'})
                continue
            if len(files) >= min(self.limits.max_files, getattr(provider, 'context_file_limit', self.limits.max_files)):
                omissions.append({'path':path, 'reason':'file_limit'})
                continue
            try:
                source = cached.get(path) or provider.read(snapshot, path, side)
                check_deadline(deadline)
                source.content.decode('utf-8')
                if source.path != path or source.snapshot_id != snapshot.id or source.side != side or source.revision_sha != snapshot.revision(side):
                    raise GraphUnavailable('source_identity')
                actual = hashlib.sha256(source.content).hexdigest()
                if actual != source.content_sha256:
                    raise GraphUnavailable('source_hash')
                if used + len(source.content) > self.limits.max_source_bytes:
                    omissions.append({'path':path, 'reason':'source_limit'})
                    continue
            except (InputError, UnicodeError):
                omissions.append({'path':path, 'reason':'source_unavailable'})
                continue
            files.append({'path': path, 'sha256': actual, 'bytes': len(source.content)})
            bodies[path] = source.content
            used += len(source.content)
        # source_id excludes review-config hashes. Two resolves of the same commits
        # must load the same artifact. The bytes above were read through this snapshot.
        identity = {'schema': SCHEMA, 'repository': snapshot.repository_identity, 'snapshot_id': snapshot.source_id,
                    'side': side, 'revision': snapshot.revision(side), 'source_manifest_hash': digest(files),
                    'files': files, 'omissions': omissions, 'provider': self.identity,
                    'config': {'limits': asdict(self.limits), 'source_policy': 'python-regular-utf8-v1',
                               'projection': 'changed-import-consumer-first-v2', 'normalization': 'quarantine-unanchored-v1', 'validation': 'bounded-metadata-v2',
                               'parallel': False, 'max_workers': 1, 'extractor': 'raw-extract-v1',
                               'implementation': digest([hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
                                                         for name in ('graph_extract.py', 'graph_extract_worker.py')]), 'execution_profile': 'bwrap-2GiB-60cpu-120wall-v1'}}
        note(validated_sources=len(files), projection_digest=identity["source_manifest_hash"])
        return identity, bodies

    def _quarantine(self, raw, expected):
        """Build-time normalization only. LOAD never repairs untrusted artifacts."""
        if not isinstance(raw, dict) or not isinstance(raw.get('nodes'), list) or not isinstance(raw.get('edges'), list):
            raise GraphUnavailable('artifact_schema')
        if len(raw['nodes']) > self.limits.max_nodes or len(raw['edges']) > self.limits.max_edges:
            raise GraphUnavailable('graph_size_limit')
        members = {f['path'] for f in expected['files']}
        maximums = {'id':512,'label':512,'source':512,'target':512,'relation':64,'confidence':32,'source_location':32,'_origin':64,'context':128}
        quarantined, nodes, edges, tainted = [], [], [], set()
        def reason(item):
            if not isinstance(item, dict):return 'invalid_record'
            if any(k in item and (not isinstance(item[k],str) or len(item[k])>n) for k,n in maximums.items()):
                raise GraphUnavailable('artifact_field_limit')
            try:
                if relative_path(item.get('source_file')) not in members:return 'foreign_source'
            except GraphUnavailable:return 'unanchored_source'
            if not isinstance(item.get('source_location'),str) or not __import__('re').fullmatch(r'L[1-9][0-9]*',item['source_location']):return 'unanchored_location'
            return None
        for index, node in enumerate(raw['nodes']):
            why = reason(node)
            if why is None and (not isinstance(node.get('id'),str) or not node['id']):why='missing_identity'
            if why:
                quarantined.append({'kind':'node','index':index,'reason':why,'record':node})
                if isinstance(node,dict) and isinstance(node.get('id'),str):tainted.add(node['id'])
            else:nodes.append(node)
        active = {n['id'] for n in nodes}
        for index, edge in enumerate(raw['edges']):
            why = reason(edge)
            if why is None and (edge.get('source') not in active or edge.get('target') not in active or edge.get('source') in tainted or edge.get('target') in tainted):why='quarantined_or_unknown_endpoint'
            if why:quarantined.append({'kind':'edge','index':index,'reason':why,'record':edge})
            else:edges.append(edge)
        return dict(raw,nodes=nodes,edges=edges,ambiguous_node_ids=sorted(tainted & active),
                    quarantine={'input_hash':digest(raw),'records':quarantined})

    def path(self, provider, snapshot, side='head'):
        identity, _ = self._projection(provider, snapshot, side)
        return self.root / (digest(identity) + '.json')

    def _decode(self, data, expected, bodies=(), deadline=None):
        note(substage='validation', artifact_bytes=len(data))
        check_deadline(deadline)
        try:
            envelope = json.loads(data)
        except (ValueError, RecursionError) as exc:
            raise GraphUnavailable('artifact_decode') from exc
        if not isinstance(envelope, dict) or set(envelope) != {'identity', 'output_hash', 'raw'} or envelope['identity'] != expected:
            raise GraphUnavailable('artifact_identity')
        raw = envelope['raw']
        if not isinstance(raw, dict) or not isinstance(raw.get('nodes'), list) or not isinstance(raw.get('edges'), list):
            raise GraphUnavailable('artifact_schema')
        if len(raw['nodes']) > self.limits.max_nodes or len(raw['edges']) > self.limits.max_edges:
            raise GraphUnavailable('graph_size_limit')
        quarantine = raw.get('quarantine')
        ambiguous = raw.get('ambiguous_node_ids')
        if (not isinstance(quarantine, dict) or not isinstance(quarantine.get('records'), list)
                or len(quarantine['records']) > self.limits.max_nodes + self.limits.max_edges
                or not isinstance(ambiguous, list)
                or any(not isinstance(value, str) or len(value) > 512 for value in ambiguous)
                or not isinstance(raw.get('failed_sources', []), list)):
            raise GraphUnavailable('artifact_schema')
        if digest(raw) != envelope['output_hash']:
            raise GraphUnavailable('artifact_hash')
        members = {f['path'] for f in expected['files']}
        for item in (*raw['nodes'], *raw['edges']):
            check_deadline(deadline)
            if not isinstance(item, dict):
                raise GraphUnavailable('artifact_schema')
            for name, maximum in (('id',512),('label',512),('source',512),('target',512),('relation',64),('confidence',32),('source_location',32),('_origin',64),('context',128)):
                if name in item and (not isinstance(item[name],str) or len(item[name]) > maximum):
                    raise GraphUnavailable('artifact_field_limit')
            if 'source_file' in item and relative_path(item['source_file']) not in members:
                raise GraphUnavailable('foreign_source')
        check_deadline(deadline)
        return GraphArtifact(encode(expected | {'output_hash': envelope['output_hash']}), encode(raw), tuple(sorted(dict(bodies).items())))

    def load(self, provider, snapshot, side='head', *, deadline=None):
        try:
            note(substage='cache', cache_status='lookup')
            self._trusted_root(provider)
            if not self.root.is_dir():
                note(cache_status='miss')
                raise GraphUnavailable('artifact_missing')
            expected, bodies = self._projection(provider, snapshot, side, deadline)
            note(substage='cache')
            data = bounded_file(self.root / (digest(expected) + '.json'), self.limits.max_artifact_bytes, cache=True)
            artifact = self._decode(data, expected, bodies, deadline)
            note(cache_status='hit')
            return artifact
        except GraphUnavailable:
            raise
        except FileNotFoundError as exc:
            note(cache_status='miss')
            raise GraphUnavailable('artifact_missing') from exc
        except (OSError, ValueError, TypeError, KeyError, RecursionError, InputError) as exc:
            raise GraphUnavailable('artifact_unavailable:' + type(exc).__name__) from exc

    def build(self, provider, snapshot, side='head', *, extractor=None, deadline=None, reuse=False):
        """Index an explicit pinned projection; publish one validated envelope atomically."""
        if extractor is None:
            try:
                from core.repository_knowledge.graph_extract import RestrictedGraphifyExtractor
            except ImportError as exc:
                raise GraphUnavailable('restricted_extractor_unavailable') from exc
            extractor = RestrictedGraphifyExtractor(deadline=deadline)
        expected, bodies = self._projection(provider, snapshot, side, deadline)
        if not bodies:
            raise GraphUnavailable('no_eligible_python_source')
        note(substage='lock')
        self._trusted_root(provider)
        self.root.mkdir(parents=True, exist_ok=True, mode=0o700)
        self._trusted_root(provider)
        key = digest(expected)
        # Cache root is caller-owned, never derived from target paths.
        try:
            import fcntl
        except ImportError as exc:
            raise GraphUnavailable('atomic_cache_unavailable') from exc
        fd = os.open(self.root / (key + '.lock'), os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW | os.O_NONBLOCK, 0o600)
        with os.fdopen(fd, 'a+b') as lock:
            if not _trusted_file(os.fstat(lock.fileno())):
                raise GraphUnavailable('invalid_lock')
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError as exc:
                raise GraphUnavailable('artifact_build_busy') from exc
            # Reuse only a fully validated envelope for this exact projection.
            if reuse:
                try:
                    data = bounded_file(self.root / (key + '.json'), self.limits.max_artifact_bytes, cache=True)
                    artifact = self._decode(data, expected, bodies, deadline)
                    note(cache_status='hit')
                    return artifact
                except (OSError, ValueError, TypeError, KeyError, RecursionError):
                    check_deadline(deadline)
            note(substage='materialization', cache_status='building')
            with tempfile.TemporaryDirectory(prefix='graphify-build-') as work:
                projection = Path(work) / 'source'
                projection.mkdir()
                for path, content in bodies.items():
                    p = projection / path
                    p.parent.mkdir(parents=True, exist_ok=True)
                    p.write_bytes(content)
                note(substage='extraction')
                check_deadline(deadline)
                raw = extractor.extract(projection, expected)
                note(substage='source_authentication')
                check_deadline(deadline)
                for path, content in bodies.items():
                    if bounded_file(projection / path, self.limits.max_source_bytes) != content:
                        raise GraphUnavailable('index_source_drift')
                current, _ = self._projection(provider, snapshot, side, deadline)
                if current != expected:
                    raise GraphUnavailable('snapshot_source_drift')
                note(substage='quarantine')
                check_deadline(deadline)
                raw = self._quarantine(raw, expected)
                envelope = encode({'identity': expected, 'output_hash': digest(raw), 'raw': raw})
                if len(envelope) > self.limits.max_artifact_bytes:
                    raise GraphUnavailable('artifact_size_limit')
                artifact = self._decode(envelope, expected, bodies, deadline)
                note(substage='publication')
                check_deadline(deadline)
                with tempfile.NamedTemporaryFile(dir=self.root, prefix=key + '.', suffix='.tmp', delete=False) as out:
                    temporary = Path(out.name)
                    try:
                        out.write(envelope)
                        out.flush()
                        os.fsync(out.fileno())
                        check_deadline(deadline)
                        os.replace(temporary, self.root / (key + '.json'))
                        note(cache_status='built')
                    finally:
                        temporary.unlink(missing_ok=True)
                return artifact


class EphemeralGraphStore:
    """Lazy local extraction for a review without a configured artifact cache."""

    def load(self, provider, snapshot, side, *, deadline=None):
        # ReviewRuntime owns the pair allocation. Only standalone calls need a default.
        limit = deadline if deadline is not None else time.monotonic() + 8.0
        check_deadline(limit)
        with tempfile.TemporaryDirectory(prefix='ct-snapshot-') as root:
            store = SnapshotGraphStore(root)
            return store.build(provider, snapshot, side, deadline=limit)
