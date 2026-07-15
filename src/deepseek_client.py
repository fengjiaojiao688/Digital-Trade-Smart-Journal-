from __future__ import annotations

import logging
import os
import time
from dataclasses import dataclass, field

import requests
from dotenv import load_dotenv
from tenacity import (
    retry,
    retry_if_exception,
    stop_after_attempt,
    wait_exponential,
    before_sleep_log,
)

logger = logging.getLogger("deepseek_client")


def _is_retryable(exception: Exception) -> bool:
    """判断异常是否可重试（429/5xx/连接超时/响应中断）。"""
    if isinstance(exception, requests.exceptions.Timeout):
        return True
    if isinstance(exception, requests.exceptions.ConnectionError):
        return True
    if isinstance(exception, (
        requests.exceptions.ChunkedEncodingError,
        requests.exceptions.ContentDecodingError,
    )):
        return True  # 响应中途断开 → 重试
    if isinstance(exception, requests.exceptions.HTTPError):
        status = getattr(exception.response, "status_code", None)
        return status in (429, 500, 502, 503, 504)
    return False


@dataclass
class DeepSeekClient:
    api_key: str | None = None
    model: str | None = None
    base_url: str | None = None
    max_retries: int = 3
    timeout: int = 120
    reasoning_effort: str | None = None       # "high" / "medium" / "low"（仅 deepseek-v4-pro）
    enable_thinking: bool = False              # V4 Pro 思考模式
    _rate_limit_reset: float = field(default=0.0, init=False, repr=False)

    def __post_init__(self) -> None:
        load_dotenv()
        self.api_key = self.api_key or os.getenv("DEEPSEEK_API_KEY")
        self.model = self.model or os.getenv("DEEPSEEK_MODEL", "deepseek-chat")
        self.base_url = (
            self.base_url or os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com/v1")
        ).rstrip("/")

    @property
    def enabled(self) -> bool:
        return bool(self.api_key)

    def chat(
        self,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.2,
        max_input_chars: int = 28000,
    ) -> str:
        """发送 chat completion 请求，带自动重试和 rate limit 处理。

        Args:
            system_prompt: 系统提示词
            user_prompt: 用户提示词
            temperature: 温度参数
            max_input_chars: user_prompt 最大字符数，超出则截断并警告

        Returns:
            模型回复文本（不含 reasoning_content，后者仅内部日志记录）
        """
        if not self.enabled:
            raise RuntimeError("DeepSeek API key is not configured.")

        # 输入长度保护
        user_content = user_prompt
        if len(user_prompt) > max_input_chars:
            logger.warning(
                "user_prompt too long (%d chars), truncating to %d chars",
                len(user_prompt),
                max_input_chars,
            )
            user_content = user_prompt[:max_input_chars]

        return self._call_with_retry(system_prompt, user_content, temperature)

    @retry(
        retry=retry_if_exception(_is_retryable),
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=2, min=2, max=30),
        before_sleep=before_sleep_log(logger, logging.WARNING),
        reraise=True,
    )
    def _call_with_retry(self, system_prompt: str, user_content: str, temperature: float) -> str:
        """实际 API 调用，tenacity 负责重试逻辑。"""
        # 检查 rate limit 冷却期
        now = time.monotonic()
        if now < self._rate_limit_reset:
            wait_sec = self._rate_limit_reset - now + 1
            logger.info("Rate limit cooling, waiting %.1fs", wait_sec)
            time.sleep(wait_sec)

        # 构建请求体
        body: dict = {
            "model": self.model,
            "temperature": temperature,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_content},
            ],
        }

        # deepseek-v4-pro 特有参数
        if self.reasoning_effort:
            body["reasoning_effort"] = self.reasoning_effort
        if self.enable_thinking:
            body["thinking"] = {"type": "enabled"}

        response = requests.post(
            f"{self.base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            json=body,
            timeout=self.timeout,
        )

        # 处理 rate limit（429）
        if response.status_code == 429:
            retry_after = response.headers.get("Retry-After", "5")
            try:
                self._rate_limit_reset = time.monotonic() + int(retry_after)
            except ValueError:
                self._rate_limit_reset = time.monotonic() + 5
            response.raise_for_status()

        response.raise_for_status()
        payload = response.json()
        message = payload["choices"][0]["message"]

        # thinking 模式下，reasoning_content 仅记录日志，不返回给调用方
        reasoning = message.get("reasoning_content", "")
        if reasoning:
            logger.info(
                "reasoning_tokens=%s content_tokens=%s",
                payload.get("usage", {}).get("reasoning_tokens", "?"),
                payload.get("usage", {}).get("completion_tokens", "?"),
            )

        return message["content"]
