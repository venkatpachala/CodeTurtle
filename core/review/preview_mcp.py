"""Narrow stdio preview adapter. Workspace is explicitly owner-selected."""
from pathlib import Path
from core.review import preview
from core.review.artifacts import read_json_bounded

class PreviewTools:
    def __init__(self,workspace):
        from threading import BoundedSemaphore
        self._admission=BoundedSemaphore(1)
        self.workspace=Path(workspace).resolve(strict=True)
        if not self.workspace.is_dir():raise ValueError('workspace must be a directory')
    def path(self,path):
        value=(self.workspace/path).resolve()
        if not value.is_relative_to(self.workspace):raise ValueError('outside authorized workspace')
        return value
    def review(self,repo,base,head,output):
        if not self._admission.acquire(blocking=False):raise ValueError("preview busy; no work queued")
        try:return self._review(repo,base,head,output)
        finally:self._admission.release()
    def _review(self,repo,base,head,output):
        from core.input.snapshot import GitSnapshotProvider
        source=Path(GitSnapshotProvider(self.path(repo)).identity).resolve()
        if not source.is_relative_to(self.workspace):raise ValueError('Git root outside authorized workspace')
        target=self.path(output)
        if target.suffix!='.json' or '.git' in target.parts:raise ValueError('JSON artifact path required')
        if target.exists():raise ValueError('output already exists')
        result=preview.local_review(self.path(repo),base,head,target,model=False)
        return dict(artifact=str(target.relative_to(self.workspace)),disposition=result.policy_outcome.review_disposition,exit_code=result.policy_outcome.exit_code)
    def report(self,path,finding_id=None):
        artifact=self.path(path);raw=read_json_bounded(artifact);raw=raw.get('result',raw)
        snapshot=(raw.get('provenance') or {}).get('input_snapshot') or (raw.get('provenance') or {}).get('verification_snapshot') or {}
        source=snapshot.get('repository_identity')
        if not source or not Path(source).resolve().is_relative_to(self.workspace):raise ValueError('source outside authorized workspace')
        from core.input.snapshot import GitSnapshotProvider
        if not Path(GitSnapshotProvider(source).identity).is_relative_to(self.workspace):raise ValueError('Git root outside authorized workspace')
        return preview.report(artifact,finding_id)


def create_server(workspace):
    try:from mcp.server.mcpserver import MCPServer as FastMCP
    except ImportError:from mcp.server.fastmcp import FastMCP
    import contextlib,sys
    tools=PreviewTools(workspace);server=FastMCP('CodeTurtle report-only preview')
    @server.tool()
    def review_local(repo:str,base:str,head:str,output:str)->dict:
        """Static committed review only; no model, execution or publication authority."""
        with contextlib.redirect_stdout(sys.stderr):return tools.review(repo,base,head,output)
    @server.tool()
    def report(path:str)->dict:
        return tools.report(path)
    @server.tool()
    def explain(path:str,finding_id:str)->dict:
        return tools.report(path,finding_id)
    @server.tool()
    def status(path:str)->dict:
        result=tools.report(path)
        return dict(disposition=result['disposition'],exit_code=result['exit_code'],native_quality='UNQUALIFIED')
    return server
