"""Local pass-and-play Flask application."""
import json
import os
from pathlib import Path
from secrets import token_hex
from threading import RLock
from time import sleep

from flask import Flask, abort, redirect, render_template, request, url_for

import game as rules
from economy import statement
import star_finances
from computer import DESCRIPTIONS, PORTRAITS, PRESETS, apply_computer_move, computer_move
from localization import LANGUAGES, localized_message, translator


def create_app(save_path=None, developer=False):
    app = Flask(__name__)
    path = Path(save_path or os.environ.get('POSTSTORI_SAVE', Path(app.instance_path) / 'active.json'))
    developer = developer or os.environ.get('POSTSTORI_DEV') == '1'
    lock = RLock()
    results = None
    setup_token = token_hex(24)
    app.jinja_env.globals.update(fields=rules.FIELDS, characters=rules.CHARACTERS,
                                 awards=rules.AWARDS, board=enumerate, icons=rules.ICONS,
                                 skill=rules.skill, requirements=rules.requirements,
                                 project_size=rules.PROJECT_SIZE, build_requirements=rules.build_requirements,
                                 projects_per_industry=rules.projects_per_industry, field_complete=rules.field_complete,
                                 computer_presets=PRESETS, computer_descriptions=DESCRIPTIONS, computer_portraits=PORTRAITS,
                                 player_name=rules.name, format_coins=star_finances.format_coins)

    @app.after_request
    def no_cache(response):
        if request.endpoint != 'static':
            response.headers['Cache-Control'] = 'no-store'
        return response

    def load():
        if path.exists():
            state = json.loads(path.read_text(encoding='utf-8'))
            if state['version'] == 1:
                upgrade_game(state)
            if state['version'] == 2:
                upgrade_complete_builds(state)
            if state['version'] == 3:
                upgrade_game_modes(state)
            if state['version'] == 4:
                upgrade_coins(state)
            if state['version'] == 5:
                upgrade_build_counteroffers(state)
            if state['version'] == 6:
                upgrade_retired_skills(state)
            if state['version'] == 7:
                upgrade_playtest_rules(state)
                save(state)
            rules.life_events.upgrade_deck(state)
            for player in state['players']:
                if player.get('computer') and player['name'] == 'Ludvig':
                    player['name'] = 'Ludwig'
            if state.get('real_world_costs'):
                state['trophy_mode'] = 'competitive'
            return state
        return results

    def save(state):
        nonlocal results
        rules.validate(state)
        if state['phase'] == 'finished':
            path.unlink(missing_ok=True)
            results = state
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            temp = path.with_suffix('.tmp')
            temp.write_text(json.dumps(state, ensure_ascii=False), encoding='utf-8')
            # On Windows a scanner can briefly open either file without delete sharing.
            for attempt in range(4):
                try:
                    temp.replace(path)
                    break
                except PermissionError:
                    if attempt == 3:
                        raise
                    sleep(0.025 * (attempt + 1))

    def page(state, error=None, form=None):
        language = state.get('language', 'en') if state else selected_language()
        locale = dict(language=language, tr=translator(language),
                      msg=lambda text: localized_message(language, text))
        if state is None:
            return render_template('setup.html', error=error, setup_token=setup_token,
                                   form=form or {}, developer=developer,
                                   language_chosen=request.cookies.get('poststori_language') in LANGUAGES, **locale)
        if state['phase'] == 'finished':
            return render_template('results.html', g=state, results=rules.award_results(state),
                                   metrics=rules.playtest_metrics(state) if developer else None, **locale)
        positions = {i: [] for i in range(36)}
        active_players = rules.order(state, rules.active_players(state))
        for p in active_players:
            person = state['players'][p]
            positions[person['position']].append((p, person))
        cells = []
        for i in range(len(rules.BOARD)):
            label = rules.board_square(state, i)
            if i < 10:
                row, col = 1, i + 1
            elif i < 19:
                row, col = i - 8, 10
            elif i < 28:
                row, col = 10, 28 - i
            else:
                row, col = 37 - i, 1
            cells.append(dict(i=i, label=label, row=row, col=col, players=positions[i]))
        summaries = {}
        project_statements = {}
        available_projects = set(rules.project_keys(state))
        for field in state['fields']:
            summaries[field] = []
            shown_numbers = range(1, rules.projects_per_industry(state) + 1)
            for number in shown_numbers:
                key = f'{field}|{number}'
                slots = state['projects'].get(key)
                locked = slots is None and key not in available_projects
                slots = slots or [None] * rules.PROJECT_SIZE
                if all(slots):
                    project_statements[key] = star_finances.project_view(state, slots)
                totals = {p: sum(slot is not None and slot['owner'] == p for slot in slots)
                          for p in [*range(len(state['players'])), -1]}
                summaries[field].append(dict(number=number, slots=slots, totals=totals, locked=locked,
                                              missing=state['missing'].get(f'{field}|{number}', []),
                                              filled=sum(slot is not None for slot in slots)))
        available = rules.controls(state)
        learning = rules.learning_options(state, available)
        for category in ('ready', 'shared'):
            if category in learning:
                learning[category] = ', '.join(locale['msg'](project) for project in learning[category])
        pending = state['prompt']
        card_reveal = pending and ('card' in pending or state.get('event') and 'changes' in pending)
        return render_template('board.html', g=state, error=error, cells=cells,
                                summaries=summaries, project_statements=project_statements, controls=available,
                               learning=learning, cpu_move=computer_move(state) if not error else None,
                               seats=active_players[1:],
                               finances={p: statement(state, p) for p in active_players},
                               cpu_pause=bool(card_reveal),
                               cpu_delay=2100 + 260 * len(state['movement']) if state.get('movement') else 1500,
                               completed=sum(all(slots) for slots in state['projects'].values()),
                               developer=developer, event_types=dict.fromkeys(rules.EVENTS),
                               metrics=rules.playtest_metrics(state) if developer else None, **locale)

    def selected_language():
        choice = request.cookies.get('poststori_language', 'en')
        return choice if choice in LANGUAGES else 'en'

    @app.get('/language/<language>')
    def choose_language(language):
        if language not in LANGUAGES:
            abort(404)
        response = redirect(url_for('home', welcome=1) if request.args.get('welcome') == '1'
                            else url_for('home'), code=303)
        response.set_cookie('poststori_language', language, max_age=365 * 24 * 60 * 60,
                            httponly=True, samesite='Lax')
        return response

    @app.get('/')
    def home():
        with lock:
            return page(load())

    @app.post('/start')
    def start():
        nonlocal results, setup_token
        with lock:
            if request.form.get('token') != setup_token:
                abort(403)
            if path.exists() or results is not None:
                return redirect(url_for('home'), code=303)
            form = request.form
            try:
                count = int(form.get('count', '1'))
                rules.require(1 <= count <= 4, 'Choose one to four players.')
                choices = [form.get(f'computer{i}', '') for i in range(count)]
                choices = ['Ludwig' if choice == 'Ludvig' else choice for choice in choices]
                rules.require(all(not choice or choice in PRESETS for choice in choices), 'Choose a listed computer player.')
                rules.require(any(not choice for choice in choices), 'Keep at least one human player.')
                players = [(choice or form.get(f'name{i}', ''), form.get(f'character{i}', ''))
                           for i, choice in enumerate(choices)]
                seed = (form.get('seed') if developer else None) or token_hex(12)
                mode = form.get('game_length', 'short')
                state = rules.new_game(players, form.getlist('field'), seed, mode,
                                       tax_season=form.get('tax_season') == 'on',
                                       real_world_costs=form.get('real_world_costs') == 'on',
                                       trophy_mode=form.get('trophy_mode', 'celebration'),
                                       long_projects=form.get('long_projects', 2, type=int) if mode == 'full' else 2)
                state['token'] = token_hex(24)
                state['language'] = selected_language()
                for i, (player, choice) in enumerate(zip(state['players'], choices)):
                    if choice:
                        style = form.get(f'computer_style{i}', 0, type=int)
                        rules.require(style in range(-2, 3), 'Choose a position for the computer player.')
                        player.update(computer=PRESETS[choice], computer_style=style)
                save(state)
            except (ValueError, rules.RuleError) as error:
                return page(None, str(error), form), 400
            setup_token = token_hex(24)
            return redirect(url_for('home'), code=303)

    @app.post('/play')
    def play():
        nonlocal results
        with lock:
            state = load()
            if state is None:
                return redirect(url_for('home'), code=303)
            if request.form.get('token') != state['token']:
                abort(403)
            if request.form.get('revision') != str(state['revision']):
                return redirect(url_for('home'), code=303)
            action = request.form.get('action', '')
            if action == 'reset':
                path.unlink(missing_ok=True)
                results = None
                return redirect(url_for('home'), code=303)
            try:
                if action == 'end_game':
                    rules.end_early(state)
                elif action.startswith('dev_') and developer:
                    developer_command(state, action, request.form)
                else:
                    move = computer_move(state)
                    if action != 'toggle_learning':
                        state.update(movement=[], switched=False)
                    if action == 'computer_step':
                        rules.require(move is not None, 'It is your turn.')
                        entries = apply_computer_move(state, move)
                        state['computer_result'] = entries[-1] if entries else ''
                    else:
                        rules.require(move is None, 'Wait for the computer to finish its move.')
                        state.pop('computer_result', None)
                        choice = request.form.get('choice')
                        price = request.form.get('price')
                        terms = [request.form.get(field, type=int)
                                 for field in ('loan_amount', 'loan_fee', 'loan_rounds')]
                        rules.command(state, action, int(choice) if choice is not None else None,
                                      card=request.form.get('card'), price=int(price) if price else None,
                                      loan_terms=terms if all(value is not None for value in terms) else None)
                state['revision'] += 1
                save(state)
            except (ValueError, rules.RuleError) as error:
                return page(load(), str(error)), 400
            return redirect(url_for('home'), code=303)

    return app


def upgrade_game(state):
    """Keep the active players, cards, and valid contributions from a V1 save."""
    for key, old_slots in state['projects'].items():
        field = key.split('|')[0]
        slots = [None] * rules.PROJECT_SIZE
        for slot in filter(None, old_slots):
            target = next((i for i, occupied in enumerate(slots)
                           if not occupied and rules.fits(state, field, i, slot['card'])), None)
            if target is None:
                rules.return_card(state, slot['card'])
            else:
                slots[target] = slot
        state['projects'][key] = slots
    state.update(version=2, missing={}, movement=[], switched=False, revision=state['revision'] + 1)
    if state['prompt']:
        option = state['prompt']['options'][0][1]
        command = option[0]
        if command in ('draw_pile', 'make_room'):
            state['prompt'] = None
            rules.draw_prompt(state, option[1], option[2])
            if command == 'draw_pile':
                rules.spend(state, 'draw')
            rules.advance(state)
        elif command in ('build_do', 'withdraw', 'transfer', 'exchange', 'consent'):
            state['prompt'] = None
            if command == 'transfer':
                source = state['event']['history_index']
                options = rules.event_options(state, 'mine')
                player = state['active']
                if options:
                    rules.prompt(state, f'{rules.name(state, player)}, choose whose stars to take', [
                        [f'{rules.project_name(key)} · {rules.name(state, partner)}',
                         ['transfer', key, partner, player]]
                        for key in options
                        for partner in sorted(rules.owners(state['projects'][key]) - {player})
                    ], state['event']['title'])
                else:
                    state['discard'].append(state['event']['id'])
                    state['event'] = None
                    state['queue'] = [entry for entry in state['queue'] if entry[0] != 'event_done']
                    state['history'] = state['history'][:source]
                    rules.start_event(state)
            rules.advance(state)
    rules.log(state, 'Projects now use two project skills, Money Skill, and Management Skill.')
    rules.finish_if_complete(state)
    if state['phase'] == 'finished':
        if state['event']:
            state['discard'].append(state['event']['id'])
            state['event'] = None
        # Preserve any two-card reveal already in progress before dropping its prompt.
        if state['prompt'] and state['prompt']['options'][0][1][0] == 'keep':
            for card in state['prompt']['options'][0][1][2:]:
                rules.return_card(state, card)
        state.update(prompt=None, queue=[])
    rules.advance_turn_if_needed(state)


def upgrade_complete_builds(state):
    removed = [key for key, slots in state['projects'].items() if not all(slots)]
    for key in removed:
        slots = state['projects'].pop(key)
        for slot in filter(None, slots):
            player = slot['contributor']
            card = slot['card']
            if len(rules.hand(state, player)) < rules.CAP:
                rules.hand(state, player).append(card)
                destination = f"{rules.name(state, player)}’s hand"
            else:
                rules.return_card(state, card)
                destination = 'the supply'
            rules.log(state, f'{rules.skill(state, card)} from {rules.project_name(key)} returned to {destination}.')
    for field in state['fields']:
        first, second = f'{field}|1', f'{field}|2'
        if first not in state['projects'] and second in state['projects']:
            state['projects'][first] = state['projects'].pop(second)

    state.update(version=3, missing={}, revision=state['revision'] + 1)
    if state['prompt']:
        options = state['prompt']['options']
        first_option = options[0][1][0]
        if state['phase'] == 'actions' and first_option in ('build_target', 'build_do', 'withdraw', 'build_list'):
            rules.show_build_list(state)
        elif first_option == 'transfer' and removed:
            if state['event']:
                state['deck'].append(state['event']['id'])
                state['event'] = None
                state['queue'] = [entry for entry in state['queue'] if entry[0] != 'event_done']
            state['prompt'] = None
            rules.start_event(state)
            rules.advance(state)
    rules.advance_turn_if_needed(state)


def upgrade_game_modes(state):
    state.update(version=4, game_length='short', revision=state['revision'] + 1)
    state['deck'].append(14)  # Bonus Draw in the legacy deck.
    if state['prompt'] and state['prompt']['options'][0][1][0] == 'trade_do':
        option = state['prompt']['options'][0][1]
        rules.spend(state, 'trade')
        state['prompt']['options'] = [['Accept', option], ['Decline', ['trade_decline', option[2]]]]
    if state['prompt'] and state['prompt']['options'][0][1][0] in ('build_target', 'build_do', 'build_list'):
        rules.show_build_list(state)


def upgrade_coins(state):
    state.update(version=5, revision=state['revision'] + 1)
    for person in state['players']:
        person.update(coins=0, counters=0)
    if state['prompt']:
        first_option = state['prompt']['options'][0][1]
        if state['phase'] == 'landing' and first_option[0] in ('trade_do', 'consent', 'request_skill'):
            state['prompt'] = None
            rules.trade_prompt(state, free=True)
            rules.advance(state)
        elif state['phase'] == 'actions' and first_option[0] in (
                'build_target', 'build_do', 'build_list', 'build_partner', 'build_offer'):
            rules.show_build_list(state)


def upgrade_build_counteroffers(state):
    state.update(version=6, revision=state['revision'] + 1)
    if state['prompt']:
        options = [option for _, option in state['prompt']['options']]
        if len(options) == 2 and options[0][0] == 'build_do' and options[1][0] == 'build_decline':
            rules.show_build_offer(state, *options[0][1:])


def upgrade_retired_skills(state):
    state.update(version=7, retired=[], revision=state['revision'] + 1)
    for field in state['fields']:
        rules.retire_field_skills(state, field)
    pending = state['prompt']
    if not pending:
        rules.advance_turn_if_needed(state)
        return
    option = pending['options'][0][1]
    if option[0] == 'keep':
        _, player, *revealed = option
        usable = []
        for card in revealed:
            if rules.field_complete(state, state['cards'][card]['pile']):
                rules.return_card(state, card)
            else:
                usable.append(card)
        if len(usable) < len(revealed):
            state['prompt'] = None
            if usable:
                rules.reveal(state, player, usable[0])
            else:
                remaining = sum(map(len, state['piles'].values()))
                if remaining:
                    rules.draw_prompt(state, player, min(2, remaining), 'Your previous draw included retired skills.')
    elif references_retired_card(pending['options'], set(state['retired'])):
        state['prompt'] = None
        if option[0] == 'make_room_random':
            _, player, count, _ = option[:4]
            rules.draw_prompt(state, player, count, 'Some skills were retired from your hand.')
        elif state['phase'] == 'landing' and option[0] in ('request_skill', 'consent', 'trade_do'):
            rules.trade_prompt(state, free=True)
        else:
            rules.log(state, 'A pending choice was closed because it included a retired skill.')
    rules.advance(state)
    rules.advance_turn_if_needed(state)


def references_retired_card(option, retired):
    if isinstance(option, list):
        return any(references_retired_card(part, retired) for part in option)
    return isinstance(option, str) and option in retired


def upgrade_playtest_rules(state):
    state.update(version=8, tax_season=False, trophy_mode='competitive',
                 used_actions=state.get('used_actions', []),
                 actions=min(state['actions'], rules.ACTIONS), revision=state['revision'] + 1)
    state['deck'].extend(range(15, 22))  # Repair cards in the legacy deck.
    if state['phase'] == 'dice':
        rules.command(state, 'dice_continue')


def developer_command(state, action, form):
    rules.require(not state['prompt'] and state['phase'] != 'finished', 'Finish the current choice first.')
    p = state['active']
    if action == 'dev_move':
        position = int(form.get('position', '0'))
        rules.require(0 <= position < 36)
        state['players'][p]['position'] = position
    elif action == 'dev_event':
        state.update(phase='landing', actions=rules.ACTIONS, queue=[['actions']])
        rules.start_event(state, form.get('event'))
        rules.advance(state)
    elif action == 'dev_skill':
        card = form.get('card')
        pile = state['cards'].get(card, {}).get('pile')
        rules.require(pile is not None and card in state['piles'][pile], 'That card is no longer in supply.')
        rules.require(len(rules.hand(state, p)) < rules.CAP, 'The active player has a full hand.')
        state['piles'][pile].remove(card)
        rules.receive(state, p, card)
    elif action == 'dev_shared':
        rules.require(len(state['players']) > 1, 'A shared project needs two players.')
        field = form.get('field')
        key = f'{field}|1'
        rules.require(field in state['fields'] and key not in state['projects'], 'Choose an unstarted project.')
        selected = []
        count = rules.PROJECT_SIZE if form.get('complete') else 3
        for i in range(count):
            pile = field if i < 2 else rules.GENERAL
            card = next((c for c in state['piles'][pile]
                         if c not in selected and rules.fits(state, field, i, c)), None)
            rules.require(card is not None, 'This scenario needs the matching cards in supply.')
            selected.append(card)
        slots = [None] * rules.PROJECT_SIZE
        for i, card in enumerate(selected):
            state['piles'][state['cards'][card]['pile']].remove(card)
            player = (p + i % 2) % len(state['players'])
            slots[i] = dict(card=card, owner=player, contributor=player)
        state['projects'][key] = slots
        rules.log(state, f'Developer scenario added {rules.project_name(key)}.')
        rules.retire_field_skills(state, field)
        rules.finish_if_complete(state)
    elif action == 'dev_round':
        state['round'] += 1
        state['turn'] += len(state['players'])
    else:
        raise rules.RuleError('Unknown developer control.')
    rules.validate(state)


app = create_app()

if __name__ == '__main__':
    app.run(host='127.0.0.1', port=int(os.environ.get('PORT', '5000')))
