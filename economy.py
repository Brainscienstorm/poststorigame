"""Construction financing, loan servicing, and bank auctions for PostStori."""
import game as rules
import star_finances

BANK = -1
BANK_PLANS = ((3, 4), (5, 3), (9, 2))


def pay(game, payer, recipient, amount, reason):
    if payer != BANK:
        rules.require(0 <= amount <= game['players'][payer]['coins'], 'You do not have enough coins.')
        game['players'][payer]['coins'] -= amount
    if recipient != BANK:
        game['players'][recipient]['coins'] += amount
    entry = f'{rules.name(game, payer)} paid {amount} coins to {rules.name(game, recipient)} for {reason}.'
    rules.log(game, entry, 'payment')
    return entry


def terms(rounds, payment):
    return f'{payment} coins per round for {rounds} rounds ({rounds * payment} total)'


def installments(total, rounds):
    regular, extra = divmod(total, rounds)
    return [[amount, count] for amount, count in ((regular + 1, extra), (regular, rounds - extra)) if count]


def schedule_for(loan):
    if 'schedule' in loan:
        return loan['schedule']
    full, last = divmod(loan['remaining'], loan['payment'])
    return [[amount, count] for amount, count in ((loan['payment'], full), (last, bool(last))) if count]


def statement(game, player):
    sections = {'Owed to the bank': [], 'Owed to players': [], 'Lent to players': []}
    for loan in game.get('loans', []):
        if player == loan['borrower']:
            section = 'Owed to the bank' if loan['lender'] == BANK else 'Owed to players'
            other = loan['lender']
        elif player == loan['lender']:
            section, other = 'Lent to players', loan['borrower']
        else:
            continue
        schedule = schedule_for(loan)
        fee = loan.get('fee')
        if fee is None and loan['lender'] == BANK and loan.get('payment') in (2, 3, 4):
            fee = next(payment * rounds - loan['principal'] for rounds, payment in BANK_PLANS
                       if payment == loan['payment'])
        total = loan['principal'] + fee if fee is not None else None
        sections[section].append(dict(
            other=rules.name(game, other), principal=loan['principal'], total=total,
            fee=fee, remaining=loan['remaining'], due=loan['due'],
            rounds=sum(count for _, count in schedule), schedule=schedule,
            extensions=loan.get('extensions', int(loan.get('extended', False))),
        ))
    return {section: rows for section, rows in sections.items() if rows}


def draft_borrower(game):
    plan = game.get('financing')
    return plan['charges'][plan['index']][0] if plan else game['active']


def lending_limit(game, lender):
    plan = game.get('financing')
    if not plan:
        return game['players'][lender]['coins']
    reserved = {player: cost for player, cost, _ in plan['charges'][:plan['index']]}
    return cash_after_offers(game, lender) - reserved.get(lender, 0)


def loan_choices(game, player):
    return [[f'Ask {rules.name(game, lender)} for a loan', ['economy_peer', lender, 1]]
            for lender in rules.order(game, rules.active_players(game))
            if lender != player and lending_limit(game, lender) > 0]


def start_build(game, key, placements, partner, prepaid, contributors):
    contributions = {}
    for _, card in placements:
        player = contributors[card]
        contributions.setdefault(player, []).append(card)
    game['financing'] = dict(key=key, placements=placements, partner=partner, prepaid=prepaid,
                             charges=[[p, 10 if partner is None else 2 * len(cards), cards[0]]
                                      for p, cards in contributions.items()],
                             index=0, loans=[], asked=[])
    finance_next(game)


def cash_after_offers(game, player):
    return game['players'][player]['coins'] + sum(
        loan['principal'] * (int(loan['borrower'] == player) - int(loan['lender'] == player))
        for loan in game['financing']['loans']
    )


def finance_next(game):
    plan = game['financing']
    if plan['index'] == len(plan['charges']):
        notices = game.setdefault('payment_notices', [])
        loan_fees = {}
        for loan in plan['loans']:
            entry = pay(game, loan['lender'], loan['borrower'], loan['principal'],
                        f'construction loan for {rules.project_name(plan["key"])}')
            notices.append([loan['borrower'] if loan['lender'] == BANK else loan['lender'], entry])
            borrower = loan['borrower']
            loan_fees[borrower] = loan_fees.get(borrower, 0) + loan.get('fee', loan['remaining'] - loan['principal'])
        for player, cost, _ in plan['charges']:
            entry = pay(game, player, BANK, cost, f'building {rules.project_name(plan["key"])}')
            notices.append([player, entry])
        game.setdefault('loans', []).extend(plan['loans'])
        del game['financing']
        rules.complete_build(game, plan['key'], plan['placements'], plan['partner'],
                             prepaid=plan['prepaid'], funded=True, loan_fees=loan_fees)
        return
    player, cost, _ = plan['charges'][plan['index']]
    cash = cash_after_offers(game, player)
    options = []
    if cash >= cost:
        options.append(['Pay with coins', ['economy_cash']])
    else:
        options.extend([f'Bank loan · {terms(rounds, payment)}',
                        ['economy_bank_review', BANK, 10, rounds, payment]]
                       for rounds, payment in BANK_PLANS)
        options.extend([label, option]
                       for label, option in loan_choices(game, player) for lender in [option[1]]
                       if [player, lender] not in plan['asked']
                       and not any(loan['borrower'] == lender for loan in plan['loans']))
    options.append(['Cancel build', ['economy_cancel']])
    rules.prompt(game, f'{rules.name(game, player)}, pay {cost} coins to build', options,
                 f'{rules.project_name(plan["key"])} · You have {cash} coins. · '
                 'Skip the next payday before repayments start.', actor=player)


def review_request(game, lender, principal, *plan_terms):
    borrower = draft_borrower(game)
    options = [['Accept loan', ['economy_agree', lender, principal, *plan_terms]]]
    detail = f'{principal} coins borrowed · {terms(*plan_terms)}'
    options.extend([['Back', ['economy_finance_back']], ['Cancel build', ['economy_cancel']]])
    rules.prompt(game, 'Review loan', options, detail, actor=borrower)
    rounds, payment = plan_terms
    attach_summary(game, [principal, rounds * payment - principal, rounds])


def return_to_options(game):
    if game.get('financing'):
        finance_next(game)
    else:
        rules.trade_prompt(game)


def draft_peer(game, lender, original=None):
    borrower = draft_borrower(game)
    actor = lender if original else borrower
    maximum = lending_limit(game, lender)
    plan = game.get('financing')
    shortfall = 1 if not plan else max(1, plan['charges'][plan['index']][1] - cash_after_offers(game, borrower))
    values = original or [min(maximum, shortfall), 1, 3]
    back = ['economy_peer_response', lender, original, False] if original else ['economy_finance_back']
    rules.prompt(game, f'{rules.name(game, actor)}, set the loan terms', [
        ['Review loan', ['economy_peer_review', lender, original]],
        ['Back', back],
    ], f'{rules.name(game, borrower)} would borrow from {rules.name(game, lender)}.', actor=actor)
    game['prompt']['loan_form'] = dict(maximum=maximum, amount=values[0], fee=values[1],
                                       rounds=min(values[2], values[0] + values[1]))


def peer_summary(game, lender, values, original):
    amount, fee, rounds = values
    rules.require(1 <= amount <= lending_limit(game, lender) and fee >= 1 and 1 <= rounds <= amount + fee,
                  'Enter an available whole-coin amount, a price of at least 1, and a round for each payment.')
    actor = lender if original else draft_borrower(game)
    rules.prompt(game, 'Review loan', [
        ['Send counteroffer' if original else 'Send loan request', ['economy_peer_send', lender, values, bool(original)]],
        ['Back', ['economy_peer_edit', lender, original, values]],
        ['Cancel', ['economy_finance_back']],
    ], 'Skip the next payday before repayments start.', actor=actor)
    attach_summary(game, values)


def attach_summary(game, values):
    amount, fee, rounds = values
    game['prompt']['loan_summary'] = dict(amount=amount, fee=fee, rounds=rounds, total=amount + fee,
                                           schedule=installments(amount + fee, rounds))


def peer_response(game, lender, values, counter):
    borrower = draft_borrower(game)
    actor = borrower if counter else lender
    options = [['Accept', ['economy_peer_agree', lender, values]]]
    if not counter:
        options.append(['Counteroffer', ['economy_counter_draft', lender, values]])
    options.append(['Decline', ['economy_finance_back']])
    rules.prompt(game, f'{rules.name(game, actor)}, accept these loan terms?', options,
                 f'{rules.name(game, borrower)} would borrow from {rules.name(game, lender)}.', actor=actor)
    attach_summary(game, values)


def quote(game, lender, principal, *original_terms, counter=False):
    player = game['financing']['charges'][game['financing']['index']][0]
    actor = player if counter else lender
    options = []
    for rounds in (2, 3, 5):
        for payment in range(principal // rounds + 1, principal // rounds + 4):
            options.append([terms(rounds, payment),
                            ['economy_offer', lender, principal, rounds, payment, counter]])
    if original_terms:
        options.append(['Back', ['economy_show_offer', lender, principal, *original_terms, False]])
    rules.prompt(game, f'{rules.name(game, actor)}, choose loan terms',
                 options + [['Decline', ['economy_finance_back']]],
                 f'{rules.name(game, player)} would borrow {principal} coins from {rules.name(game, lender)}.',
                 actor=actor)


def offer(game, lender, principal, rounds, payment, counter):
    player = game['financing']['charges'][game['financing']['index']][0]
    options = [['Accept', ['economy_agree', lender, principal, rounds, payment]]]
    if not counter:
        options.append(['Counteroffer', ['economy_counter', lender, principal, rounds, payment]])
    options.append(['Decline', ['economy_finance_back']])
    actor = lender if counter else player
    rules.prompt(game, f'{rules.name(game, actor)}, accept these loan terms?', options,
                 f'{principal} coins borrowed · {terms(rounds, payment)} · '
                 'Skip the next payday before repayments start.', actor=actor)


def agree(game, lender, principal, rounds, payment):
    fund(game, lender, principal, rounds * payment - principal, rounds)


def fund(game, lender, principal, fee, rounds):
    borrower = draft_borrower(game)
    total = principal + fee
    loan = dict(borrower=borrower, lender=lender, principal=principal, fee=fee,
                remaining=total, schedule=installments(total, rounds), due=game['round'] + 2, extensions=0)
    if lender != BANK:
        rules.require(1 <= principal <= lending_limit(game, lender), 'You do not have enough coins.')
    if not game.get('financing'):
        rules.spend(game, 'trade')
        game.setdefault('loans', []).append(loan)
        entry = pay(game, lender, borrower, principal, 'a player loan')
        game.setdefault('payment_notices', []).append([borrower, entry])
        notice(game, lender, entry)
        return
    plan = game['financing']
    player, cost, _ = plan['charges'][plan['index']]
    plan['loans'].append(dict(loan, key=plan['key']))
    if cash_after_offers(game, player) >= cost:
        plan['index'] += 1
    finance_next(game)


def find_slot(game, loan):
    return next(slot for slot in game['projects'][loan['key']] if slot['card'] == loan['card'])


def balances(game, player):
    owed = sum(loan['remaining'] for loan in game.get('loans', []) if loan['borrower'] == player)
    receivable = sum(loan['remaining'] for loan in game.get('loans', []) if loan['lender'] == player)
    return owed, receivable


def notice(game, player, entry):
    rules.prompt(game, 'Payment notice', [['Continue', ['skip']]], entry, actor=player)


def next_payment(game):
    loan = next((loan for loan in game.get('loans', []) if loan['due'] <= game['round']), None)
    if loan is None:
        return False
    borrower, lender = loan['borrower'], loan['lender']
    schedule = schedule_for(loan)
    amount = schedule[0][0]
    if game['players'][borrower]['coins'] >= amount:
        reason = f'loan on {rules.project_name(loan["key"])}' if loan.get('key') else 'a player loan'
        entry = pay(game, borrower, lender, amount, reason)
        loan['remaining'] -= amount
        schedule[0][1] -= 1
        loan['schedule'] = [row for row in schedule if row[1]]
        loan['due'] += 1
        if not loan['remaining']:
            game['loans'].remove(loan)
            if loan.get('key'):
                person = game['players'][borrower]
                still_owed = any(other['borrower'] == borrower and other.get('key') == loan['key'] for other in game['loans'])
                if not still_owed and loan['key'] not in person.get('failed_risks', []):
                    person.setdefault('repaid_projects', []).append(loan['key'])
        notice(game, borrower, entry)
    else:
        options = [['Settle missed payment', ['economy_default']]]
        used = extensions_used(loan)
        if used < 3:
            options.insert(0, ['Ask for an extension', ['economy_extension']])
        rules.prompt(game, f'{rules.name(game, borrower)}, you owe {amount} coins',
                     options, f'{rules.name(game, lender)} · Extensions used: {used} of 3', actor=borrower)
    return True


def due_loan(game):
    return next(loan for loan in game['loans'] if loan['due'] <= game['round'])


def extensions_used(loan):
    return loan.get('extensions', int(loan.get('extended', False)))


def extension(game):
    loan = due_loan(game)
    borrower, lender = loan['borrower'], loan['lender']
    if lender == BANK:
        rules.prompt(game, 'Bank extension', [
            ['Accept · One more round', ['economy_extend', 0]],
            ['Back', ['economy_payment_back']],
        ], f'{loan["remaining"]} coins left before the extension.', actor=borrower)
    else:
        rules.prompt(game, f'{rules.name(game, lender)}, give one more round?', [
            ['Accept', ['economy_extend', 0]],
            ['Decline', ['economy_default']],
        ], f'{rules.name(game, borrower)} is asking for one more round.',
            actor=lender)


def extend(game, extra):
    loan = due_loan(game)
    rules.require(extensions_used(loan) < 3)
    schedule = schedule_for(loan)
    if extra:
        amount, count = schedule[-1]
        schedule[-1:] = ([[amount, count - 1]] if count > 1 else []) + [[amount + extra, 1]]
    loan.update(due=game['round'] + 1, extensions=extensions_used(loan) + 1,
                remaining=loan['remaining'] + extra, schedule=schedule)
    rules.log(game, f'{rules.name(game, loan["borrower"])} got one more round to pay.'
              f' {loan["remaining"]} coins left on the loan.', 'payment')


def default(game, key=None):
    loan = due_loan(game)
    borrower, lender = loan['borrower'], loan['lender']
    available = {key: sorted((slot for slot in slots if slot and slot['owner'] == borrower),
                             key=lambda slot: game['cards'][slot['card']]['pile'] != rules.GENERAL)
                 for key, slots in game['projects'].items() if all(slots) and borrower in rules.owners(slots)}
    if not available:
        leave_table(game, borrower)
        return
    if key is None and lender != BANK:
        rules.prompt(game, f'{rules.name(game, lender)}, choose a project to take one star', [
            [rules.project_name(project), ['economy_take_star', project]] for project in available
        ], actor=lender)
        return
    if key is None:
        key = min(available, key=lambda project: (game['cards'][available[project][0]['card']]['pile'] != rules.GENERAL, project))
    slot = available[key][0]
    star_finances.transfer(game, slot, lender, 'Loan settlement')
    game['loans'].remove(loan)
    if loan.get('key'):
        game['players'][borrower].setdefault('failed_risks', []).append(loan['key'])
    if lender == BANK:
        game.setdefault('bank_stars', []).append(dict(key=key, card=slot['card'],
                                                       borrower=borrower, due=game['round']))
    entry = (f'{rules.name(game, lender)} took {rules.name(game, borrower)}’s star in '
             f'{rules.project_name(key)}. The loan is closed.')
    rules.log(game, entry, 'stars')
    notice(game, borrower, entry)


def leave_table(game, borrower):
    person = game['players'][borrower]
    person['left'] = True
    while person['hand']:
        rules.return_card(game, person['hand'].pop())
    game['loans'] = [loan for loan in game['loans'] if loan['borrower'] != borrower]
    for loan in game['loans']:
        if loan['lender'] == borrower:
            loan['lender'] = BANK
    entry = f'{rules.name(game, borrower)} leaves the table.'
    rules.log(game, entry, 'payment')
    if not rules.active_players(game):
        rules.end_early(game)
        return
    if game['first'] == borrower:
        game['first'] = rules.next_seat(game, borrower)
    if game['active'] == borrower:
        game['active'] = rules.next_seat(game, borrower)
        game['switched'] = True
    notice(game, borrower, entry)


def auction_next(game):
    auction = game.get('auction')
    if auction is None:
        star = next((star for star in game.get('bank_stars', []) if star['due'] <= game['round']), None)
        if star is None:
            return
        count = len(game['players'])
        bidders = sorted(rules.active_players(game),
                         key=lambda p: (p - star['borrower'] - 1) % count)
        auction = game['auction'] = dict(star=star, bidders=bidders, amount=0, leader=None, index=0)
    candidates = auction['bidders']
    leader = auction['leader']
    if not candidates or candidates == [leader]:
        star = auction['star']
        del game['auction']
        if leader is None:
            next(item for item in game['bank_stars'] if item['card'] == star['card'])['due'] = game['round'] + 1
        else:
            entry = pay(game, leader, BANK, auction['amount'], f'a star in {rules.project_name(star["key"])}')
            star_finances.transfer(game, find_slot(game, star), leader, 'Bank auction', price=auction['amount'])
            game['bank_stars'] = [item for item in game['bank_stars'] if item['card'] != star['card']]
            notice(game, leader, entry)
        return
    index = auction['index'] % len(candidates)
    if candidates[index] == leader:
        index = (index + 1) % len(candidates)
    auction['index'] = index
    bidder = candidates[index]
    minimum = auction['amount'] + 1
    maximum = game['players'][bidder]['coins']
    options = [['Pass', ['economy_pass_bid']]]
    if maximum >= minimum:
        options.insert(0, ['Place bid', ['economy_bid']])
    best = f'Highest bid: {auction["amount"]} coins' if leader is not None else 'No bids yet'
    rules.prompt(game, f'{rules.name(game, bidder)}, bid for a bank star', options,
                 f'{rules.project_name(auction["star"]["key"])} · {best}', actor=bidder)
    if maximum >= minimum:
        game['prompt']['price'] = dict(minimum=minimum, maximum=maximum)


def advance(game):
    if not game.get('real_world_costs') or game['prompt'] or game['phase'] == 'finished':
        return
    if game.get('payment_notices'):
        notice(game, *game['payment_notices'].pop(0))
        return
    if game['phase'] != 'roll':
        return
    if not game.get('auction') and next_payment(game):
        return
    while game.get('auction') or any(star['due'] <= game['round'] for star in game.get('bank_stars', [])):
        auction_next(game)
        if game['prompt']:
            break


def apply(game, action, args, price, loan_terms=None):
    if action == 'economy_cancel':
        game.pop('financing')
    elif action == 'economy_cash':
        game['financing']['index'] += 1
        finance_next(game)
    elif action == 'economy_finance_back':
        return_to_options(game)
    elif action == 'economy_bank_review':
        review_request(game, *args)
    elif action == 'economy_peer':
        draft_peer(game, args[0])
    elif action == 'economy_counter_draft':
        draft_peer(game, *args)
    elif action == 'economy_peer_review':
        rules.require(loan_terms is not None, 'Enter all three loan terms.')
        peer_summary(game, args[0], loan_terms, args[1])
    elif action == 'economy_peer_edit':
        lender, original, values = args
        draft_peer(game, lender, original)
        game['prompt']['loan_form'].update(zip(('amount', 'fee', 'rounds'), values))
    elif action == 'economy_peer_send':
        lender, values, counter = args
        borrower = draft_borrower(game)
        if counter:
            game['players'][lender]['counters'] += 1
        else:
            if game.get('financing'):
                game['financing']['asked'].append([borrower, lender])
            rules.record_initial_offer(game, borrower)
        peer_response(game, lender, values, counter)
    elif action == 'economy_peer_response':
        peer_response(game, *args)
    elif action == 'economy_peer_agree':
        lender, values = args
        fund(game, lender, *values)
    elif action == 'economy_send_peer':
        plan = game['financing']
        borrower = plan['charges'][plan['index']][0]
        plan['asked'].append([borrower, args[0]])
        rules.record_initial_offer(game, borrower)
        quote(game, *args)
    elif action == 'economy_counter':
        quote(game, *args, counter=True)
    elif action == 'economy_show_offer':
        offer(game, *args)
    elif action == 'economy_offer':
        if args[-1]:
            player = game['financing']['charges'][game['financing']['index']][0]
            game['players'][player]['counters'] += 1
        offer(game, *args)
    elif action == 'economy_agree':
        agree(game, *args)
    elif action == 'economy_extension':
        extension(game)
    elif action == 'economy_extend':
        extend(game, *args)
    elif action == 'economy_payment_back':
        next_payment(game)
    elif action == 'economy_extension_offer':
        extra, = args
        loan = due_loan(game)
        borrower = loan['borrower']
        rules.prompt(game, f'{rules.name(game, borrower)}, accept the extension?', [
            ['Accept', ['economy_extend', extra]], ['Decline', ['economy_default']],
        ], f'One more round · {extra} extra coins.', actor=borrower)
    elif action == 'economy_default':
        default(game)
    elif action == 'economy_take_star':
        default(game, *args)
    elif action in ('economy_bid', 'economy_pass_bid'):
        auction = game['auction']
        index = auction['index']
        bidder = auction['bidders'][index]
        if action == 'economy_bid':
            rules.require(price is not None and auction['amount'] < price <= game['players'][bidder]['coins'],
                          'Bid more than the current bid and only what you can pay.')
            auction.update(leader=bidder, amount=price, index=index + 1)
        else:
            auction['bidders'].pop(index)
