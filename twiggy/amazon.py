"""Sign people in with their Amazon account, through Login with Amazon.

The browser fetches a one-time code from Amazon. Only the server holds the client
secret that turns this code into an account ID. Twiggy asks for the ID alone, so it
never receives a name or an email address.
"""
from twiggy.accounts import AccountError

TOKEN_ADDRESS = "https://api.amazon.com/auth/o2/token"
PROFILE_ADDRESS = "https://api.amazon.com/user/profile"


class AmazonError(AccountError):
    """Report that Amazon did not confirm who the person is."""


def account_id(code, verifier, return_address, client_id, client_secret, *, transport=None):
    """Exchange a one-time code for the ID of an Amazon account.

    Parameters
    ----------
    code : str
        Code that Amazon added to the return address.
    verifier : str
        Secret of this browser. Amazon compares it with the challenge it saw
        first, so a stolen code is useless without it.
    return_address : str
        Address that Amazon sent the browser back to. Amazon refuses any that the
        owner did not register.
    client_id, client_secret : str
        Values of the owner's security profile at Amazon.
    transport : httpx2.BaseTransport or None, optional
        Replaces the network in tests.

    Returns
    -------
    str
        ID that stays the same for this person and this security profile.

    Raises
    ------
    AmazonError
        If Amazon refuses the code or cannot be reached. The message never repeats
        a code, a token or the secret.

    Examples
    --------
    >>> from twiggy.amazon import account_id
    >>> account_id("", "verifier", "https://example.com/", "id", "secret")
    Traceback (most recent call last):
        ...
    twiggy.amazon.AmazonError: Amazon did not confirm the sign-in. Please try again
    """
    failure = AmazonError("Amazon did not confirm the sign-in. Please try again")
    if not code:
        raise failure
    import httpx2  # Imported here so that the documentation builds without it.

    try:
        with httpx2.Client(timeout=15, transport=transport) as http:
            granted = http.post(TOKEN_ADDRESS, data={
                "grant_type": "authorization_code", "code": code, "code_verifier": verifier,
                "redirect_uri": return_address, "client_id": client_id, "client_secret": client_secret})
            granted.raise_for_status()
            known = http.get(PROFILE_ADDRESS, headers={"Authorization": f"Bearer {granted.json()['access_token']}"})
            known.raise_for_status()
            found = known.json()["user_id"]
        if not isinstance(found, str) or not found:
            raise ValueError("no ID")
    except (httpx2.HTTPError, ValueError, KeyError, TypeError):
        raise failure from None
    return found
