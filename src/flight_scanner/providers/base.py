from __future__ import annotations

import os
from abc import ABC, abstractmethod

import httpx

from ..models import Fare, Query

# In Claude Code cloud sessions the network proxy injects the real key into
# requests for the provider's host, so a placeholder is enough there.
PLACEHOLDER_KEY = "injected-by-proxy"


class Provider(ABC):
    name: str
    key_env: str

    def __init__(self, client: httpx.Client | None = None) -> None:
        self.client = client or httpx.Client(timeout=30)
        self.api_key = os.environ.get(self.key_env, PLACEHOLDER_KEY)

    @abstractmethod
    def search(self, query: Query) -> list[Fare]: ...
