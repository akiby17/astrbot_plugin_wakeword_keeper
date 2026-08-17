from __future__ import annotations

import re

from astrbot.api import AstrBotConfig, logger
from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.provider import ProviderRequest
from astrbot.api.star import Context, Star
from astrbot.core.message.components import Plain


class WakeWordKeeper(Star):
    """Restore custom wake words stripped by AstrBot before the LLM request."""

    def __init__(self, context: Context, config: AstrBotConfig):
        super().__init__(context)
        self.config = config

    def _words(self) -> list[str]:
        raw = self.config.get("wake_words", ["hina"])
        if isinstance(raw, str):
            raw = [raw]
        if not isinstance(raw, list):
            raw = []

        case_sensitive = bool(self.config.get("case_sensitive", False))
        result: list[str] = []
        seen: set[str] = set()

        for item in raw:
            word = str(item or "")
            if not word:
                continue

            if word.startswith("/") and not self.config.get(
                "preserve_slash_prefixes", False
            ):
                continue

            key = word if case_sensitive else word.casefold()
            if key in seen:
                continue

            seen.add(key)
            result.append(word)

        # Longer wake words first, e.g. "hina" before "hi".
        result.sort(key=len, reverse=True)
        return result

    def _starts_with(self, text: str, prefix: str) -> bool:
        if self.config.get("case_sensitive", False):
            return text.startswith(prefix)
        return text.casefold().startswith(prefix.casefold())

    def _match_word(self, original: str) -> tuple[str, str] | None:
        for configured in self._words():
            if not self._starts_with(original, configured):
                continue

            matched = original[: len(configured)]
            suffix = original[len(configured) :]

            whitespace = ""
            m = re.match(r"^\s+", suffix)
            if m:
                whitespace = m.group(0)

            return matched, whitespace

        return None

    @staticmethod
    def _get_original_message(event: AstrMessageEvent) -> str:
        """Get message text before AstrBot strips the wake prefix."""

        # Some AstrBot builds may explicitly preserve the original text.
        try:
            value = event.get_extra("astrbot_original_message_str")
            if isinstance(value, str) and value.strip():
                return value.strip()
        except Exception:
            pass

        # AstrBot 4.x wake checking mutates event.message_str, while the
        # underlying AstrBotMessage usually still keeps the platform text.
        try:
            value = getattr(event.message_obj, "message_str", None)
            if isinstance(value, str) and value.strip():
                return value.strip()
        except Exception:
            pass

        # Cross-platform fallback: rebuild plain text from the message chain.
        try:
            parts: list[str] = []
            for comp in event.get_messages():
                if isinstance(comp, Plain):
                    parts.append(comp.text)

            value = "".join(parts).strip()
            if value:
                return value
        except Exception:
            pass

        # raw_message may be plain text on some adapters.
        try:
            raw = getattr(event.message_obj, "raw_message", None)
            if isinstance(raw, str) and raw.strip():
                return raw.strip()
        except Exception:
            pass

        # Last resort; this may already have the wake prefix stripped.
        try:
            value = str(getattr(event, "message_str", "") or "").strip()
            if value:
                return value
        except Exception:
            pass

        return ""

    def _already_present(self, text: str, word: str) -> bool:
        text = str(text or "").lstrip()
        return bool(text) and self._starts_with(text, word)

    # Run late among normal LLM request hooks so other prompt processors are
    # less likely to overwrite the restored wake word.
    @filter.on_llm_request(priority=-999999)
    async def restore_wake_word(
        self,
        event: AstrMessageEvent,
        req: ProviderRequest,
    ):
        if not self.config.get("enabled", True):
            return

        original = self._get_original_message(event)
        prompt = getattr(req, "prompt", None)

        if not original or not isinstance(prompt, str):
            return

        match = self._match_word(original)
        if match is None:
            return

        matched_word, original_whitespace = match

        if self._already_present(prompt, matched_word):
            return

        restore_mode = str(self.config.get("restore_mode", "prefix_only"))

        if restore_mode == "original_message":
            req.prompt = original
        else:
            spacing_mode = str(self.config.get("spacing_mode", "original"))

            if spacing_mode == "space":
                joiner = " "
            elif spacing_mode == "none":
                joiner = ""
            else:
                joiner = original_whitespace

            body = prompt.lstrip()
            req.prompt = (
                matched_word
                if not body
                else f"{matched_word}{joiner}{body}"
            )

        if self.config.get("debug_log", False):
            logger.info(
                "[WakeWordKeeper] restored wake word %r: %r -> %r",
                matched_word,
                prompt,
                req.prompt,
            )

    @filter.command("wakekeeper_status")
    async def wakekeeper_status(self, event: AstrMessageEvent):
        words = self._words()
        yield event.plain_result(
            "Wake Word Keeper\n"
            f"状态：{'启用' if self.config.get('enabled', True) else '关闭'}\n"
            f"保留唤醒词：{', '.join(words) if words else '（未配置）'}"
        )
