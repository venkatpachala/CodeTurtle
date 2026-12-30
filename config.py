from pydantic_settings import BaseSettings
from pydantic import ConfigDict, Field, field_validator
from dotenv import load_dotenv
import os
import sys

# ~/.codeturtle/config.toml first, then cwd .env (does not override existing env).
from core.user_config import apply_user_config_to_environ, home_dir, repos_dir

apply_user_config_to_environ()
# Preview source repositories are data, never an implicit provider/credential file.
_preview_cli = len(sys.argv)>1 and sys.argv[1]=='preview'
if not _preview_cli:load_dotenv()


class Settings(BaseSettings):
    # LLM Configuration
    llm_backend: str = "ollama"
    rules_enabled: bool = True
    verification_enabled: bool = True
    ollama_model: str = "qwen2.5:7b"
    ollama_base_url: str = "http://localhost:11434"
    ollama_context_tokens: int = Field(default=8192, ge=1024, le=32768)
    # OpenAI is explicit. Defaults preserve the existing 22_000-character pack.
    openai_model: str = "gpt-6.2-sol"
    openai_reasoning_effort: str = "low"
    openai_timeout_seconds: int = Field(default=180, ge=1, le=600)
    openai_spend_lane: str = "sol_baseline"
    openai_spend_limit_nano: int = 370_000_000
    openai_qualification_limit_nano: int = 20_000_000
    openai_sol_baseline_limit_nano: int = 250_000_000
    openai_sol_graph_limit_nano: int = 100_000_000
    # Opt-in OpenAI proof overflow ceiling. The default admits the original cap.
    openai_proof_character_limit: int | None = Field(default=None, ge=1000, le=44_000)
    proof_decomposition_enabled: bool = False
    context_character_limit: int = Field(default=22000, ge=1000, le=200_000)
    # auto follows graphify_enabled. lexical and graph_assisted are explicit profiles.
    retrieval_profile: str = "graph_assisted"  # combined is an explicit alias
    retrieval_initial_queries: int = Field(default=16, ge=1, le=64)
    retrieval_max_queries: int = Field(default=64, ge=1, le=64)
    retrieval_initial_spans: int = Field(default=80, ge=1, le=256)
    retrieval_max_spans: int = Field(default=256, ge=1, le=256)
    retrieval_initial_characters: int = Field(default=100000, ge=1000, le=500000)
    retrieval_max_characters: int = Field(default=500000, ge=1000, le=500000)
    retrieval_initial_graph_depth: int = Field(default=2, ge=1, le=4)
    retrieval_max_graph_depth: int = Field(default=4, ge=1, le=4)
    analysis_workers: int = Field(default=2, ge=1, le=2)
    graphify_refresh_cache: bool = False

    @field_validator("ollama_model", "ollama_base_url", "llm_backend", mode="before")
    @classmethod
    def _strip_llm(cls, v):
        return str(v).strip() if v is not None and str(v).strip() else v

    # GitHub
    github_token: str = ""

    # Paths
    memory_path: str = str(home_dir() / "memory")
    traces_path: str = str(home_dir() / "traces")

    model_config = ConfigDict(
        env_file=None if _preview_cli else ".env",
        extra="ignore",
    )
    # Graphify (structural knowledge)
    graphify_enabled: bool = False
    # Optional sealed-snapshot lead artifacts; reviews never build implicitly.
    graphify_snapshot_artifact_dir: str = ""
    codebase_memory_artifact_dir: str = ""
    graphify_graph_path: str = "graphify-out/graph.json"
    graphify_http_url: str = "http://localhost:8080/mcp"
    graphify_python: str = sys.executable
    graphify_project_path: str = ""
    # empty = ~/.codeturtle/repos
    repos_root: str = ""
    graphify_graph_filename: str = "graphify-out/graph.json"
    graphify_transport: str = "stdio"
    graphify_only_retrieval: bool = True
    neo4j_enabled: bool = False

    # Phase 4.3 — optional isolated pytest (off by default)
    execute_tests: bool = False
    execute_timeout_s: int = 120
    execute_max_files: int = 8
    execute_install: bool = False
    execute_install_timeout_s: int = 180
    execute_allow_npm: bool = True
    execute_allow_npm_scripts: bool = False
    execute_network: bool = False

    inline_max: int = 8
    inline_lockfile: bool = False

    coverage_merge_min: float = 0.5
    runtime: str = "v4"
    bundle_max: int = 4
    agent_max_steps: int = 4


settings = Settings()
if not (getattr(settings, "repos_root", None) or "").strip():
    settings.repos_root = str(repos_dir())
