"""Decide which dishes a user may have.

These rules read structured catalogue fields only. Names, descriptions and
messages from a model can never make a dish eligible.
"""
from twiggy.accounts import DIETS, AccountError, normalize_allergens

# Dish types each diet permits. Jain also needs the dish's own Jain flag.
DIET_TYPES = {
    "veg": frozenset({"veg"}),
    "jain": frozenset({"veg"}),
    "eggetarian": frozenset({"veg", "egg"}),
    "nonveg": frozenset({"veg", "egg", "nonveg"}),
}


def combine_restrictions(profile, *, diet=None, allergens=()):
    """Add limits from one request to the user's saved limits.

    Parameters
    ----------
    profile : dict
        Saved profile with ``diet`` and ``allergens``.
    diet : str or None, optional
        Extra diet for this request. A dish must then satisfy both diets.
    allergens : iterable of str, optional
        Extra exclusions accepted by :func:`twiggy.accounts.normalize_allergens`.

    Returns
    -------
    dict
        ``diets`` and ``allergens`` that all apply. The result is never looser
        than the profile, whatever the request says.

    Raises
    ------
    twiggy.accounts.AccountError
        If the diet or an allergen is unknown.

    Examples
    --------
    >>> from twiggy.eligibility import combine_restrictions
    >>> profile = {"diet": "veg", "allergens": ["peanut"]}
    >>> combine_restrictions(profile, diet="nonveg", allergens=["milk"])
    {'diets': ['nonveg', 'veg'], 'allergens': ['dairy', 'peanut']}
    >>> combine_restrictions(profile, diet="keto")
    Traceback (most recent call last):
        ...
    twiggy.accounts.AccountError: diet: use veg, jain, eggetarian, nonveg
    """
    diets = {profile["diet"]} | ({diet} if diet is not None else set())
    if not diets <= set(DIETS):
        raise AccountError("diet: use " + ", ".join(DIETS))
    return {"diets": sorted(diets),
            "allergens": sorted({*profile["allergens"], *normalize_allergens(allergens)})}


def dish_conflicts(dish, restrictions):
    """List every reason a dish is not allowed.

    Parameters
    ----------
    dish : dict
        Catalogue dish with ``veg_type``, ``jain_friendly`` and ``allergens``.
    restrictions : dict
        Result of :func:`combine_restrictions`.

    Returns
    -------
    list of str
        Reasons such as ``diet: jain`` or ``allergen: peanut``, diets first.
        An empty list means the dish is allowed.

    Raises
    ------
    KeyError
        If safety metadata is missing. A missing field is never read as safe.

    Notes
    -----
    This covers diet and allergens only. Opening hours, price and location are
    separate checks. An allowed dish has no listed conflict, which is not a
    promise that a kitchen is free of an allergen.

    Examples
    --------
    >>> from twiggy.eligibility import dish_conflicts
    >>> chaat = {"veg_type": "veg", "jain_friendly": False, "allergens": ["peanut"]}
    >>> dish_conflicts(chaat, {"diets": ["jain"], "allergens": ["peanut", "soy"]})
    ['diet: jain', 'allergen: peanut']
    >>> dish_conflicts(chaat, {"diets": ["veg"], "allergens": ["soy"]})
    []
    >>> dish_conflicts({"veg_type": "veg", "jain_friendly": True}, {"diets": ["veg"], "allergens": []})
    Traceback (most recent call last):
        ...
    KeyError: 'allergens'
    """
    kind, jain, tags = dish["veg_type"], dish["jain_friendly"], dish["allergens"]
    reasons = [f"diet: {diet}" for diet in restrictions["diets"]
               if kind not in DIET_TYPES[diet] or (diet == "jain" and not jain)]
    return reasons + [f"allergen: {tag}" for tag in restrictions["allergens"] if tag in tags]
