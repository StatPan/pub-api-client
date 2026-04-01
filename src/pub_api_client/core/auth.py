"""서비스키 인코딩 관리.

data.go.kr 서비스키는 base64 인코딩되어 +, /, = 등의 문자를 포함한다.
포털에서 제공하는 키가 이미 URL 인코딩된 경우와 그렇지 않은 경우가 혼재하며,
HTTP 클라이언트가 params를 자동 인코딩하면서 이중 인코딩이 발생하는 것이
가장 흔한 장애 원인이다.

ServiceKey는 입력값을 항상 decoded(raw) 형태로 정규화한다.
params에 decoded 값을 전달하면 HTTP 클라이언트가 정확히 1회만 인코딩한다.
"""

from __future__ import annotations

from urllib.parse import unquote


class ServiceKey:
    """공공데이터포털 서비스키 래퍼.

    인코딩/디코딩 상태에 관계없이 입력을 받아 정규화한다.
    """

    __slots__ = ("_decoded",)

    def __init__(self, key: str):
        # 반복 디코딩: 이미 디코딩된 키는 unquote해도 변하지 않음
        self._decoded = unquote(unquote(key))

    @property
    def decoded(self) -> str:
        """디코딩된 원본 키. query params에 전달용."""
        return self._decoded

    def __str__(self) -> str:
        return self._decoded

    def __repr__(self) -> str:
        return f"ServiceKey('{self._decoded[:8]}...')"
