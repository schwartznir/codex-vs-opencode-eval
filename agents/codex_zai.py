"""Codex arms for GLM-5.3 that ship a Codex model catalog into the task container.

Harbor's built-in Codex agent uploads config.toml only, so `model_catalog_json`
(which Z.ai's official Codex setup requires) needs its file uploaded too.

  CodexZaiCatalog        Z.ai's documented setup: configs/zai_models.json.
                         On codex-cli 0.173.0 its `"base_instructions": ""` is taken
                         literally, so Codex sends NO base prompt.
  CodexZaiCatalogPrompt  Same catalog plus Codex's own base prompt restored via
                         model_instructions_file (the prompt Codex would use for an
                         unknown model at this version).

  CodexProxyCatalogPrompt  Through the fairness proxy (any provider): configs/proxy_models.json
                         (Z.ai's entry minus the freeform apply_patch tool, which does not
                         survive the Chat Completions bridge) + Codex's base prompt.

Use in a job config:  import_path: agents.codex_zai:CodexZaiCatalog
(run harbor from the repo root so `agents` is importable, e.g. PYTHONPATH=.)
"""

from pathlib import Path
from typing import Any, override

from harbor.agents.installed.codex import Codex
from harbor.environments.base import BaseEnvironment
from harbor.models.agent.context import AgentContext

CONFIGS = Path(__file__).resolve().parent.parent / "configs"


class CodexZaiCatalog(Codex):
    CATALOG = CONFIGS / "zai_models.json"
    INSTRUCTIONS: Path | None = None
    _REMOTE_CATALOG = "/installed-agent/codex-models.json"
    _REMOTE_INSTRUCTIONS = "/installed-agent/codex-instructions.md"

    @staticmethod
    @override
    def name() -> str:
        return "codex-zai-catalog"

    @override
    def _build_effective_config(self, openai_base_url: str | None = None) -> dict[str, Any]:
        config = super()._build_effective_config(openai_base_url)
        config["model_catalog_json"] = self._REMOTE_CATALOG
        if self.INSTRUCTIONS is not None:
            config["model_instructions_file"] = self._REMOTE_INSTRUCTIONS
        return config

    @override
    async def run(self, instruction: str, environment: BaseEnvironment, context: AgentContext) -> None:
        # Not decorated: the parent's run already applies the prompt template.
        await self._upload_config_text(
            environment, content=self.CATALOG.read_text(),
            remote_path=self._REMOTE_CATALOG, filename="models.json",
        )
        if self.INSTRUCTIONS is not None:
            await self._upload_config_text(
                environment, content=self.INSTRUCTIONS.read_text(),
                remote_path=self._REMOTE_INSTRUCTIONS, filename="instructions.md",
            )
        await super().run(instruction, environment, context)


class CodexZaiCatalogPrompt(CodexZaiCatalog):
    INSTRUCTIONS = CONFIGS / "codex_base_prompt_rust-v0.173.0.md"

    @staticmethod
    @override
    def name() -> str:
        return "codex-zai-catalog-prompt"


class CodexProxyCatalogPrompt(CodexZaiCatalogPrompt):
    CATALOG = CONFIGS / "proxy_models.json"

    @staticmethod
    @override
    def name() -> str:
        return "codex-proxy-catalog-prompt"
