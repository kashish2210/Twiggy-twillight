"""Reach an AI model through OpenRouter for Genie."""
from twiggy.genie import ModelError

ADDRESS = "https://openrouter.ai/api/v1/chat/completions"
DEFAULT_MODEL = "anthropic/claude-sonnet-5.6"
CALL_SECONDS = 40
MAX_TOKENS = 1500
# What the owner of the key can do about a refusal. This goes to the server log, not to the chat.
HINTS = {401: ". Check OPENROUTER_API_KEY", 402: ". The OpenRouter account or key has no credit left",
         404: ". Check GENIE_MODEL"}


def openrouter(key, name=DEFAULT_MODEL, *, transport=None):
    """Create a model for :func:`twiggy.genie.take_turn`.

    Parameters
    ----------
    key : str
        OpenRouter API key. It is sent only to OpenRouter and never appears in an
        error.
    name : str, optional
        OpenRouter model ID with tool support.
    transport : httpx2.AsyncBaseTransport or None, optional
        Replaces the network in tests.

    Returns
    -------
    callable
        ``await model(messages, tools)`` returns the assistant message and its
        ``prompt_tokens``, ``completion_tokens`` and ``cost`` in dollars. A
        number that OpenRouter did not report is None. It raises
        :class:`twiggy.genie.ModelError` if there is no usable answer.

    Notes
    -----
    Every call may cost money. Creating the model makes no call.

    Examples
    --------
    >>> from twiggy.model import openrouter
    >>> callable(openrouter("example-key"))
    True
    """
    async def ask(messages, tools):
        """Send one request and check the answer."""
        import httpx2  # Imported here so that the documentation builds without it.

        body = {"model": name, "messages": messages, "max_tokens": MAX_TOKENS, "usage": {"include": True}}
        if tools:
            body["tools"] = [{"type": "function", "function": tool} for tool in tools]
        try:
            async with httpx2.AsyncClient(timeout=CALL_SECONDS, transport=transport) as http:
                response = await http.post(ADDRESS, json=body, headers={"Authorization": f"Bearer {key}"})
            data = response.json()
        except httpx2.HTTPError as error:
            raise ModelError(f"OpenRouter did not answer ({type(error).__name__})", retry=True) from None
        except ValueError:
            raise ModelError(f"OpenRouter sent an unreadable answer ({response.status_code})", retry=True) from None
        if response.status_code != 200 or not isinstance(data, dict) or data.get("error"):
            # Its message is not repeated, because it may quote the request.
            raise ModelError(f"OpenRouter refused the request ({response.status_code})" + HINTS.get(response.status_code, ""),
                             retry=response.status_code in (200, 408, 429) or response.status_code >= 500)
        try:
            message = data["choices"][0]["message"]
            requests = [{"id": str(item["id"]), "type": "function", "function": {
                "name": str(item["function"]["name"]), "arguments": item["function"]["arguments"]}}
                for item in message.get("tool_calls") or []]
        except (KeyError, IndexError, TypeError, AttributeError):
            raise ModelError("OpenRouter sent an incomplete answer", retry=True) from None
        kept = {"content": message.get("content")}
        if requests:
            kept["tool_calls"] = requests
        if message.get("reasoning_details"):
            # Some models need their own reasoning back while they use tools.
            kept["reasoning_details"] = message["reasoning_details"]
        usage = data.get("usage") or {}
        return kept, {field: usage.get(field) for field in ("prompt_tokens", "completion_tokens", "cost")}
    return ask
