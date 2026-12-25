"""Keep Genie answering when one AI model fails, by going on with the next one."""
import asyncio
import logging
import time

from twiggy.genie import ModelError, without_private_notes

LOG = logging.getLogger("twiggy.relay")
# How long a model counts as not available when its service does not say how long the limit lasts,
# and how long one that failed in another way is asked last.
REST_SECONDS = 60
# A model gets this long for one request while another model could answer instead.
SWITCH_SECONDS = 20


class Relay:
    """Share several AI models between all conversations, and remember which ones can answer.

    Parameters
    ----------
    models : dict
        Models for :func:`twiggy.genie.take_turn` by name, the best one first.
    clock : callable, optional
        Returns Unix time in seconds.

    Examples
    --------
    >>> import asyncio
    >>> from twiggy.genie import ModelError
    >>> from twiggy.relay import Relay
    >>> async def busy(messages, tools):
    ...     raise ModelError("limit reached", limited=True, wait=3600)
    >>> async def ready(messages, tools):
    ...     return {"content": "Hello"}, {}
    >>> relay = Relay({"best": busy, "second": ready})
    >>> model = relay.start("best")
    >>> try:
    ...     asyncio.run(model([], []))
    ... except ModelError as error:
    ...     error.others
    True
    >>> asyncio.run(model([], []))[0]["content"]
    'Hello'
    >>> relay.available("best"), relay.available("second")
    (False, True)
    """

    def __init__(self, models, clock=time.time):
        self.models, self.clock = models, clock
        self.resting, self.doubtful = {}, {}

    def available(self, name):
        """Say if a model can answer now, as far as its service has told."""
        return self.clock() >= self.resting.get(name, 0)

    def start(self, chosen=None):
        """Return one model for one turn that stands for all of them.

        Parameters
        ----------
        chosen : str or None, optional
            Name of the model to ask first. The others follow in their order, and
            those that failed a moment ago come last.

        Returns
        -------
        callable
            Works like any model. When one fails, it raises its
            :class:`~twiggy.genie.ModelError` with ``others`` set if a different
            model is ready. The next call then asks that one, and stays with it.
        """
        names = sorted(self.models, key=lambda name: (self.clock() < self.doubtful.get(name, 0), name != chosen))
        failed, wrote = {}, {}

        def ready():
            """List the models that did not fail in this turn and are not at a limit."""
            return [name for name in names if name not in failed and self.available(name)]

        def patience(name):
            """Say how long to wait for a model that failed, or for ever if another try cannot help."""
            error = failed.get(name)
            if error is None:
                return max(0, self.resting.get(name, 0) - self.clock())
            return (error.wait or 0) if error.retry else float("inf")

        async def ask(messages, tools, heard=None):
            """Ask the first model that is ready, or the one that is ready soonest."""
            name = next(iter(ready()), None) or min(names, key=patience)
            others = any(other != name for other in ready())
            asking = True

            def hear(piece):
                """Pass on new text, but nothing that comes after the switch."""
                if asking:
                    heard(piece)
            watch = (hear,) if heard and getattr(self.models[name], "streams", False) else ()
            # Hidden thoughts and signatures fit only the model that made them.
            own = [said if not said.get("tool_calls") or wrote.get(said["tool_calls"][0]["id"]) == name
                   else without_private_notes(said) for said in messages]
            try:
                async with asyncio.timeout(SWITCH_SECONDS if others else None):
                    message, usage = await self.models[name](own, tools, *watch)
                if others and not message.get("tool_calls") and not (message.get("content") or "").strip():
                    raise ModelError("The model sent an empty answer", retry=True)
            except Exception as problem:
                error = problem
                if not isinstance(problem, ModelError):
                    if not others:
                        raise
                    # A lost request may still be billed, so it counts like one that can be repeated.
                    error = ModelError(f"The model did not answer ({type(problem).__name__})", retry=True)
                failed[name] = error
                if error.limited:
                    self.resting[name] = self.clock() + min(REST_SECONDS if error.wait is None else error.wait, 86400)
                else:
                    self.doubtful[name] = self.clock() + REST_SECONDS
                if others:
                    LOG.warning("Switching from %s to %s", name, ready()[0])
                    error.others = True
                elif len(failed) > 1:
                    # Speak for all models, so that a short limit of one of them is waited out.
                    waits = [patience(other) for other in failed]
                    error = ModelError(str(error), retry=min(waits) < float("inf"),
                                       limited=any(one.limited for one in failed.values()),
                                       wait=min(waits) if min(waits) < float("inf") else None)
                raise error from None
            finally:
                asking = False
            self.resting.pop(name, None)
            self.doubtful.pop(name, None)
            # Stay with the model that works, even if a better one is ready again before the turn ends.
            names.remove(name)
            names.insert(0, name)
            failed.pop(name, None)
            wrote.update((request["id"], name) for request in message.get("tool_calls") or [])
            return message, usage
        ask.streams = True
        return ask
