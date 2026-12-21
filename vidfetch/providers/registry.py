# vidfetch/providers/registry.py
"""Provider registry: resolves the correct provider for any URL."""

from __future__ import annotations

import logging
from typing import TYPE_CHECKING

from vidfetch.core.exceptions import ProviderError

if TYPE_CHECKING:
    from vidfetch.core.interfaces import AbstractProvider

logger = logging.getLogger(__name__)


class ProviderRegistry:
    """Maintains a list of providers and resolves the best one for a URL.

    Providers are tried in registration order.  The first provider whose
    ``can_handle`` returns ``True`` wins.  A *GenericProvider* that always
    returns ``True`` should be registered last as a fallback.

    Usage::

        registry = ProviderRegistry()
        registry.register(YouTubeProvider(wrapper))
        registry.register(GenericProvider(wrapper))
        provider = registry.resolve("https://youtube.com/watch?v=abc")
    """

    def __init__(self) -> None:
        self._providers: list[AbstractProvider] = []

    def register(self, provider: AbstractProvider) -> None:
        """Add *provider* to the registry.

        Args:
            provider: An :class:`~vidfetch.core.interfaces.AbstractProvider`
                instance.
        """
        self._providers.append(provider)
        logger.debug("Registered provider '%s'", provider.provider_id)

    def resolve(self, url: str) -> AbstractProvider:
        """Return the first provider capable of handling *url*.

        Args:
            url: Validated URL string.

        Returns:
            A matching :class:`~vidfetch.core.interfaces.AbstractProvider`.

        Raises:
            ProviderError: If no provider can handle the URL (this should
                not happen if GenericProvider is registered).
        """
        for provider in self._providers:
            if provider.can_handle(url):
                logger.debug("Resolved '%s' to provider '%s'", url, provider.provider_id)
                return provider
        raise ProviderError(f"No provider found for URL: {url}")
