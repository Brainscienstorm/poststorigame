"""Per-owner history for a project's individual stars."""
from fractions import Fraction


def income_per_round(game, slot):
    if slot['owner'] < 0:
        return 0
    return 2 if game['cards'][slot['card']]['pile'] == 'General Skills' else 1


def start(game, slot, source, *, opening=False):
    record = dict(owner=slot['owner'], round=game['round'], source=source, entries=[], opening=opening)
    slot.setdefault('ownership_history', []).append(record)
    return record


def current(game, slot):
    history = slot.get('ownership_history', [])
    if history and history[-1]['owner'] == slot['owner']:
        return history[-1]
    return start(game, slot, 'Opening ownership', opening=True)


def record(game, slot, category, amount, detail=None, *, owner=None):
    amount = Fraction(amount)
    if amount:
        ownership = current(game, slot)
        if owner is not None and ownership['owner'] != owner:
            ownership = next(row for row in reversed(slot['ownership_history']) if row['owner'] == owner)
        ownership['entries'].append(dict(
            round=game['round'], category=category, amount=[amount.numerator, amount.denominator],
            detail=detail,
        ))


def transfer(game, slot, owner, source, *, price=0):
    current(game, slot)
    record(game, slot, 'Sale proceeds', price)
    slot['owner'] = owner
    start(game, slot, source)
    record(game, slot, 'Purchase cost', -price)


def format_coins(amount, language='en', sign=False):
    amount = Fraction(amount)
    rounded = round(abs(amount) * 100)
    whole, cents = divmod(rounded, 100)
    separator = ',' if language == 'fr' else '.'
    text = f'{whole}{separator}{cents:02d}'.rstrip('0') if cents else str(whole)
    prefix = '−' if amount < 0 else '+' if sign and amount > 0 else ''
    approximation = '≈ ' if Fraction(rounded, 100) != abs(amount) else ''
    return f'{approximation}{prefix}{text}'


def summarize(records):
    costs = gains = Fraction(0)
    expenses = {}
    for ownership in records:
        for entry in ownership['entries']:
            value = Fraction(*entry['amount'])
            if value < 0:
                costs -= value
                category = entry['category']
                expenses[category] = expenses.get(category, Fraction(0)) + value
            else:
                gains += value
    return dict(costs=costs, gains=gains, net=gains - costs, expenses=expenses,
                opening=any(ownership.get('opening') for ownership in records))


def view(game, slot):
    current_owner = current(game, slot)
    owners = []
    for record in reversed(slot['ownership_history']):
        owners.append(dict(record, **summarize([record]), entries_view=[
            dict(entry, value=Fraction(*entry['amount'])) for entry in record['entries']
        ]))
    return dict(card=slot['card'], owner=slot['owner'], rate=income_per_round(game, slot),
                current=owners[0], previous=owners[1:], record=current_owner)


def project_view(game, slots):
    stars = [view(game, slot) for slot in slots if slot]
    shares = []
    for owner in dict.fromkeys(star['owner'] for star in stars):
        owned = [star for star in stars if star['owner'] == owner]
        shares.append(dict(owner=owner, count=len(owned), rate=sum(star['rate'] for star in owned),
                           **summarize([star['record'] for star in owned])))
    return dict(stars=stars, shares=shares)
