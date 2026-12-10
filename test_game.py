import json
import unittest
from collections import Counter
from random import Random
from tempfile import TemporaryDirectory
from pathlib import Path
from re import search

from app import create_app, developer_command, upgrade_complete_builds, upgrade_game
import game as r


FIELDS = list(r.FIELDS)[:4]


def game(players=2, seed='poststori'):
    state = r.new_game([(name, 'Bee') for name in ('Alex', 'Sam', 'Mia', 'Lee')[:players]],
                       FIELDS, seed)
    state['active'] = 0
    return state


def clear_hands(g):
    for p in range(len(g['players'])):
        while r.hand(g, p):
            r.return_card(g, r.hand(g, p).pop())


def give(g, p, pile, exact=None):
    card = next(card for card in g['piles'][pile] if exact is None or r.skill(g, card) == exact)
    g['piles'][pile].remove(card)
    r.hand(g, p).append(card)
    return card


def choose(g, action, predicate=lambda option: True, *, price=None, loan_terms=None):
    index = next(i for i, (_, option) in enumerate(g['prompt']['options'])
                 if option[0] == action and predicate(option))
    r.command(g, 'choose', index, price=price, loan_terms=loan_terms)


def build(g, key, count):
    r.command(g, 'build')
    choose(g, 'build_target', lambda option: option[1] == key)
    choose(g, 'build_do', lambda option: option[1] == key and len(option[2]) == count)


def shared(g, field='Bakery', done=False):
    clear_hands(g)
    developer_command(g, 'dev_shared', {'field': field, 'complete': done})


class RulesTests(unittest.TestCase):
    def test_long_game_supplies_enough_cards_for_every_project(self):
        for target, specialized, general in [(2, 8, 12), (3, 10, 16), (4, 12, 20)]:
            g = r.new_game([('Alex', 'Bee')], FIELDS, 'long-supply', 'full', long_projects=target)
            clear_hands(g)
            general_counts = Counter(r.skill(g, c) for c in g['piles'][r.GENERAL])
            self.assertEqual(general_counts, Counter({kind: general for kind in r.GENERAL_TYPES}))
            for field in FIELDS:
                counts = Counter(r.skill(g, c) for c in g['piles'][field])
                self.assertEqual(sum(counts.values()), specialized)
                copies, extra = divmod(2 * target, len(r.FIELDS[field][1:]))
                self.assertEqual(counts, {skill: copies + 1 + int(i < extra)
                                          for i, skill in enumerate(r.FIELDS[field][1:])})
                self.assertGreater(specialized - (2 * (target - 1)), max(counts.values()))
                for number in range(1, target + 1):
                    indexed = [r.skill(g, c) for c in g['piles'][field]]
                    for exact in list(dict.fromkeys(indexed))[:2]:
                        give(g, 0, field, exact)
                    for exact in r.GENERAL_TYPES:
                        give(g, 0, r.GENERAL, exact)
                    g.update(phase='actions', actions=2, used_actions=[])
                    self.assertIn(f'{field}|{number}', list(r.project_keys(g)))
                    if number < target:
                        self.assertNotIn(f'{field}|{number+1}', list(r.project_keys(g)))
                    build(g, f'{field}|{number}', 4)
                self.assertTrue(r.field_complete(g, field))
                self.assertFalse(g['piles'][field])
            self.assertEqual(g['phase'], 'finished')
            self.assertEqual(len(g['projects']), target * 4)
            r.validate(g)

    def test_long_game_accepts_one_industry_and_caps_the_selection_at_four(self):
        players = [(f'Player {i}', 'Bee') for i in range(1, 5)]
        g = r.new_game(players, ['School'], 'small-long-game', 'full', long_projects=2)
        self.assertEqual(len(g['cards']), 14)
        self.assertEqual(len(g['piles']['School']) + sum(
            g['cards'][card]['pile'] == 'School' for person in g['players'] for card in person['hand']), 8)
        with self.assertRaises(r.RuleError):
            r.new_game(players, list(r.FIELDS)[:5], 'too-many', 'full', long_projects=4)
        r.validate(g)

    def test_roll_moves_automatically_and_draft_navigation_is_free(self):
        from unittest.mock import patch

        g = game()
        with patch.object(r, 'rng', return_value=Random(2)):
            r.command(g, 'roll')
        self.assertEqual(g['players'][0]['position'], 1)
        self.assertEqual(g['movement'], [0, 1])
        self.assertEqual(g['phase'], 'actions')
        r.command(g, 'trade')
        original = g['prompt']['options'].copy()
        choose(g, 'request_skill')
        r.command(g, 'choice_back')
        self.assertEqual(g['prompt']['options'], original)
        choose(g, 'skip')
        self.assertEqual(g['actions'], 2)
        self.assertFalse(g['used_actions'])
        self.assertEqual(g['players'][0]['offers'], 0)
        r.command(g, 'pass')
        self.assertEqual(g['active'], 1)

    def test_tax_season_applies_to_every_player_on_tenth_turn_only(self):
        for enabled in (False, True):
            g = game(2)
            clear_hands(g)
            g.update(tax_season=enabled, phase='actions', actions=2, first=0, turn=9)
            g['players'][0]['coins'] = 60
            g['players'][1]['coins'] = 25
            r.command(g, 'pass')
            self.assertEqual([p['coins'] for p in g['players']], [60, 25])
            g.update(phase='actions', actions=2)
            r.command(g, 'pass')
            self.assertEqual([p['coins'] for p in g['players']], [55, 25] if enabled else [61, 26])
            if enabled:
                self.assertEqual([row['amount'] for row in g['prompt']['tax_rows']], [6, 1])
                choose(g, 'skip')
                self.assertIsNone(g['prompt'])

    def test_repairs_charge_current_owners_only_and_never_create_debt(self):
        g = game()
        shared(g, 'School', done=True)
        g['players'][0]['coins'] = 1
        g['players'][1]['coins'] = 5
        self.assertFalse(r.event_options(g, 'repair_bakery'))
        r.start_event(g, 'repair_school')
        self.assertEqual(g['event']['title'], 'School Repairs')
        self.assertEqual([p['coins'] for p in g['players']], [0, 3])
        r.validate(g)

    def test_celebration_awards_one_trophy_per_player_without_changing_scores(self):
        g = game(2)
        g['players'][0].update(coins=10, counters=3)
        g['players'][1].update(coins=5, counters=1)
        g['trophy_mode'] = 'celebration'
        celebration = r.award_results(g)
        self.assertEqual([p['awards'] for p in celebration], [['Highest Net Worth'], ['Most Coins at the End']])
        g['trophy_mode'] = 'competitive'
        competitive = r.award_results(g)
        self.assertEqual(competitive[0]['awards'], ['Highest Net Worth', 'Most Coins at the End', 'Best Negotiator'])
        self.assertEqual([p['scores'] for p in celebration], [p['scores'] for p in competitive])

    def test_last_project_retires_only_that_industry_from_all_hands_and_supply(self):
        for mode, count in [('short', 1), ('full', 2)]:
            g = game()
            g.update(game_length=mode, project_target=count)
            clear_hands(g)
            spare = give(g, 1, 'School', 'Writing')
            unrelated = give(g, 1, 'Bakery', 'Making Batter')
            for number in range(1, count + 1):
                for exact in ('Math', 'Teaching'):
                    give(g, 0, 'School', exact)
                for exact in r.GENERAL_TYPES:
                    give(g, 0, r.GENERAL, exact)
                g.update(phase='actions', actions=2, used_actions=[])
                build(g, f'School|{number}', 4)
                if number < count:
                    self.assertIn(spare, r.hand(g, 1))
                    self.assertTrue(g['piles']['School'])
            self.assertIn(unrelated, r.hand(g, 1))
            self.assertIn(spare, g['retired'])
            self.assertFalse(g['piles']['School'])
            self.assertEqual(len(g['retired']), 8 - 2 * count)
            self.assertTrue(g['piles'][r.GENERAL])
            r.validate(g)

    def test_migrate_existing_short_game_with_retired_card_in_hand(self):
        from app import upgrade_retired_skills

        g = game()
        shared(g, 'School', done=True)
        old_retired = g.pop('retired')
        spare = old_retired.pop()
        g['piles']['School'].extend(old_retired)
        r.hand(g, 1).append(spare)
        g['version'] = 6
        upgrade_retired_skills(g)
        self.assertIn(spare, g['retired'])
        self.assertNotIn(spare, r.hand(g, 1))
        self.assertFalse(g['piles']['School'])
        self.assertTrue(all(g['projects']['School|1']))
        r.validate(g)

    def test_existing_build_offer_can_counter_to_even_split(self):
        from app import upgrade_build_counteroffers

        g = game()
        clear_hands(g)
        give(g, 0, 'School', 'Reading')
        for exact in r.GENERAL_TYPES:
            give(g, 0, r.GENERAL, exact)
        give(g, 1, 'School', 'Math')
        give(g, 1, 'School', 'Teaching')
        give(g, 1, r.GENERAL, 'Money Skill')
        g.update(phase='actions', actions=2, version=5)
        original = [r.hand(g, p).copy() for p in (0, 1)]
        initial = next(placements for placements in r.build_sets(g, 'School|1', 0, 1)
                       if sum(card in original[1] for _, card in placements) == 1)
        r.prompt(g, 'Old build offer', [['Accept', ['build_do', 'School|1', initial, 1]],
                                        ['Decline', ['build_decline', 'School|1', 1]]])
        upgrade_build_counteroffers(g)
        for response in ('build_counter_decline', 'build_counter_do'):
            choose(g, 'build_counter')
            choose(g, 'send_build_counter',
                   lambda option: sum(card in original[1] for _, card in option[2]) == 2)
            self.assertEqual([r.hand(g, p) for p in (0, 1)], original)
            self.assertFalse(g['projects'])
            self.assertNotIn('build_counter', [option[0] for _, option in g['prompt']['options']])
            choose(g, response)
            if response == 'build_counter_decline':
                self.assertEqual(g['actions'], 2)
                self.assertEqual([r.hand(g, p) for p in (0, 1)], original)
                r.show_build_offer(g, 'School|1', initial, 1)
        self.assertEqual(Counter(slot['owner'] for slot in g['projects']['School|1']), {0: 2, 1: 2})
        self.assertEqual(g['actions'], 1)
        self.assertEqual(g['players'][1]['counters'], 2)
        r.validate(g)

    def test_purchase_can_counter_with_a_build_using_the_exact_requested_card(self):
        g = game()
        clear_hands(g)
        give(g, 0, 'School', 'Reading')
        give(g, 0, r.GENERAL, 'Money Skill')
        give(g, 0, r.GENERAL, 'Management Skill')
        math = give(g, 1, 'School', 'Math')
        give(g, 1, 'School', 'Math')
        g.update(phase='actions', actions=1)
        g['players'][0]['coins'] = 5
        r.command(g, 'request_skill', card=math)
        choose(g, 'price_skill_or_star')
        choose(g, 'send_purchase', price=5)
        self.assertEqual(g['actions'], 0)
        self.assertEqual(g['active'], 0)
        choose(g, 'purchase_build')
        choose(g, 'send_purchase_build')
        g = json.loads(json.dumps(g))
        choose(g, 'purchase_build_do')
        slots = g['projects']['School|1']
        self.assertIn(math, [slot['card'] for slot in slots])
        self.assertEqual(Counter(slot['owner'] for slot in slots), {0: 3, 1: 1})
        self.assertEqual([p['coins'] for p in g['players']], [5, 0])
        self.assertEqual(g['players'][1]['counters'], 1)
        self.assertEqual(g['active'], 1)
        r.validate(g)

    def test_skill_purchase_reprice_accept_or_decline(self):
        for accept in (True, False):
            g = game()
            g.update(phase='actions', actions=2)
            g['players'][0]['coins'] = 9
            card = r.hand(g, 1)[0]
            r.command(g, 'request_skill', card=card)
            choose(g, 'price_skill_or_star')
            choose(g, 'send_purchase', price=3)
            choose(g, 'purchase_counter_price')
            choose(g, 'send_counter_price', price=5)
            self.assertEqual(g['players'][0]['offers'], 1)
            self.assertEqual(g['players'][1]['counters'], 1)
            choose(g, 'purchase_do' if accept else 'trade_decline')
            self.assertEqual(card in r.hand(g, 0), accept)
            self.assertEqual([p['coins'] for p in g['players']], [4, 5] if accept else [9, 0])
            self.assertEqual(g['actions'], 1)
            self.assertEqual(g['players'][1]['counters'], 1)
            g['trophy_mode'] = 'competitive'
            players = r.award_results(g)
            self.assertIn('Best Team Player', players[0]['awards'])
            self.assertIn('Best Negotiator', players[1]['awards'])
            r.validate(g)

    def test_star_purchase_changes_income_without_moving_card_or_credit(self):
        g = game()
        shared(g, 'Bakery', done=True)
        g.update(phase='actions', actions=2, first=0)
        g['players'][0]['coins'] = 5
        slots = g['projects']['Bakery|1']
        original = [(slot['card'], slot['contributor']) for slot in slots]
        r.command(g, 'trade')
        choose(g, 'price_skill_or_star', lambda option: option[3] == 'star')
        choose(g, 'send_purchase', price=3)
        choose(g, 'purchase_do')
        self.assertEqual([(slot['card'], slot['contributor']) for slot in slots], original)
        self.assertEqual(Counter(slot['owner'] for slot in slots), {0: 3, 1: 1})
        g['actions'] = 0
        r.advance_turn_if_needed(g)
        self.assertEqual([p['coins'] for p in g['players']], [2, 3])
        g.update(phase='actions', actions=0)
        r.advance_turn_if_needed(g)
        self.assertEqual([p['coins'] for p in g['players']], [7, 6])
        r.validate(g)

    def test_matching_industry_cards_must_have_different_skill_names(self):
        g = game(1)
        clear_hands(g)
        for _ in range(2):
            give(g, 0, 'School', 'Math')
        for exact in r.GENERAL_TYPES:
            give(g, 0, r.GENERAL, exact)
        self.assertFalse(r.build_options(g, 0))
        give(g, 0, 'School', 'Teaching')
        self.assertTrue(r.build_options(g, 0))

    def test_legacy_save_keeps_contributors_and_rotates_if_turn_was_spent(self):
        g = game()
        clear_hands(g)
        slots = []
        for i, skill_name in enumerate(r.FIELDS['School'][1:]):
            for pile, exact in [('School', skill_name), (r.GENERAL, r.GENERAL_TYPES[i % 2])]:
                card = give(g, i % 2, pile, exact)
                r.hand(g, i % 2).remove(card)
                slots.append(dict(card=card, contributor=i % 2, owner=(i + 1) % 2))
        g.update(version=1, phase='actions', actions=0, projects={'School|1': slots})
        upgrade_game(g)
        self.assertEqual(g['projects']['School|1'], [slots[i] for i in (0, 2, 1, 3)])
        self.assertEqual(g['active'], 1)
        self.assertEqual(g['phase'], 'roll')
        r.validate(g)

    def test_setup_and_supply(self):
        for n in range(1, 5):
            g = game(n)
            self.assertEqual(len(g['cards']), 64)
            self.assertEqual(set(g['piles']), {*FIELDS, r.GENERAL})
            self.assertEqual(Counter(card['pile'] for card in g['cards'].values()),
                             Counter({**dict.fromkeys(FIELDS, 8), r.GENERAL: 32}))
            self.assertEqual(Counter(card['skill'] for card in g['cards'].values()
                                     if card['pile'] == r.GENERAL), Counter(dict.fromkeys(r.GENERAL_TYPES, 16)))
            self.assertTrue(all(len(p['hand']) == 2 for p in g['players']))
            repeat = game(n)
            for key in ['rng', 'deck', 'cards', 'piles', 'players', 'first']:
                self.assertEqual(g[key], repeat[key])
            r.validate(g)
        for players, fields in [([], FIELDS), ([(' ', 'Bee')], FIELDS), ([('A', 'Ant')], FIELDS),
                                ([('A', 'Fly')], FIELDS[:3]), ([('A', 'Fly')], [FIELDS[0]] * 4)]:
            with self.assertRaises(r.RuleError):
                r.new_game(players, fields, 'valid-seed')

    def test_board_and_lap(self):
        self.assertEqual(Counter(r.BOARD), {
            'Start': 1, 'Neutral': 14, 'Get a Skill': 8, 'Lose a Skill': 3,
            'Swap Skills': 4, 'Change Plans': 2, 'Life Event Card': 4})
        for start, die, laps in [(35, 1, 1), (34, 2, 1), (0, 1, 0)]:
            g = game()
            g['players'][0]['position'] = start
            r.roll(g, die)
            self.assertEqual(g['players'][0]['position'], start)
            self.assertEqual(g['phase'], 'dice')
            self.assertEqual(g['die'], die)
            r.command(g, 'dice_continue')
            self.assertEqual(g['players'][0]['position'], (start + die) % 36)
            if laps:
                self.assertEqual(g['phase'], 'landing')
                self.assertIn('got a skill', g['prompt']['title'])
                choose(g, 'skip')
            self.assertEqual(g['phase'], 'actions')
            self.assertEqual(len(r.hand(g, 0)), 2 + laps)
            self.assertEqual(g['actions'], 2)
        clear_hands(g)
        r.resolve_square(g, 'Lose a Skill')
        self.assertIn('no free skills', g['history'][-1]['text'])

    def test_random_draw_hand_cap_and_automatic_clockwise_turn(self):
        g = game(4)
        with self.assertRaises(r.RuleError):
            r.command(g, 'draw')
        g.update(phase='actions', actions=2)
        for _ in range(4):
            give(g, 0, r.GENERAL)
        old = r.hand(g, 0).copy()
        before = g['rng']
        r.command(g, 'draw')
        self.assertEqual(g['rng'], before)
        self.assertEqual(old, r.hand(g, 0))
        self.assertIn('return one', g['prompt']['title'])
        choose(g, 'make_room_random')
        self.assertEqual(len(r.hand(g, 0)), 6)
        self.assertEqual(g['actions'], 1)
        self.assertIn('got a skill', g['prompt']['title'])
        choose(g, 'skip')
        with self.assertRaises(r.RuleError):
            r.command(g, 'draw')
        r.command(g, 'pass')
        self.assertEqual(g['active'], 1)
        self.assertEqual(g['phase'], 'roll')
        self.assertTrue(g['switched'])
        self.assertNotIn('end', r.controls(g))
        r.validate(g)

    def test_draw_uses_whole_supply_without_a_pile_picker(self):
        fields_drawn = set()
        for seed in range(40):
            g = game(1, str(seed))
            g.update(phase='actions', actions=2)
            r.command(g, 'draw')
            card = r.hand(g, 0)[-1]
            fields_drawn.add(g['cards'][card]['pile'])
            self.assertIn('got a skill', g['prompt']['title'])
            r.validate(g)
        self.assertEqual(fields_drawn, {*FIELDS, r.GENERAL})

    def test_flexible_projects_use_any_two_school_skills(self):
        g = game()
        g.update(game_length='full', project_target=2)
        clear_hands(g)
        for p, school_skills in enumerate([('Math', 'Writing'), ('Teaching', 'Reading')]):
            for exact in school_skills:
                give(g, p, 'School', exact)
            for exact in r.GENERAL_TYPES:
                give(g, p, r.GENERAL, exact)
        g.update(phase='actions', actions=2)
        build(g, 'School|1', 4)
        self.assertTrue(all(g['projects']['School|1']))
        self.assertEqual(r.owners(g['projects']['School|1']), {0})
        g.update(phase='actions', active=1, actions=2, used_actions=[])
        build(g, 'School|2', 4)
        self.assertTrue(all(g['projects']['School|2']))
        self.assertFalse(any('Project 3' in label for label, _ in r.build_options(g, 1)))
        r.validate(g)

    def test_two_players_build_atomically_only_with_consent(self):
        g = game()
        clear_hands(g)
        money = give(g, 0, r.GENERAL, 'Money Skill')
        give(g, 0, r.GENERAL, 'Management Skill')
        give(g, 1, 'School', 'Teaching')
        give(g, 1, 'School', 'Math')
        g.update(phase='actions', actions=2)
        self.assertFalse(r.build_options(g, 0))
        self.assertFalse(r.build_options(g, 1))
        with self.assertRaises(r.RuleError):
            r.apply_option(g, ['build_do', 'School|1', [[2, money]]])
        self.assertFalse(g['projects'])
        self.assertIn(money, r.hand(g, 0))
        original = [r.hand(g, p).copy() for p in (0, 1)]
        for response in ('build_decline', 'build_do'):
            r.command(g, 'build')
            choose(g, 'build_target', lambda option: option[1] == 'School|1')
            choose(g, 'build_partner')
            choose(g, 'build_offer')
            self.assertEqual([r.hand(g, p) for p in (0, 1)], original)
            self.assertFalse(g['projects'])
            g = json.loads(json.dumps(g))
            choose(g, response)
            if response == 'build_decline':
                self.assertEqual(g['actions'], 2)
                self.assertEqual([r.hand(g, p) for p in (0, 1)], original)
        self.assertEqual(g['actions'], 1)
        self.assertEqual(Counter(s['owner'] for s in g['projects']['School|1']), {0: 2, 1: 2})
        self.assertTrue(all(not r.hand(g, p) for p in (0, 1)))
        self.assertEqual(r.award_results(g)[1]['projects'][0]['percent'], 50)
        r.validate(g)

    def test_collaboration_can_split_ownership_three_to_one(self):
        g = game()
        clear_hands(g)
        for exact in ('Math', 'Reading'):
            give(g, 0, 'School', exact)
        give(g, 0, r.GENERAL, 'Money Skill')
        give(g, 1, r.GENERAL, 'Management Skill')
        g.update(phase='actions', actions=2)
        r.command(g, 'build')
        choose(g, 'build_target', lambda option: option[1] == 'School|1')
        choose(g, 'build_partner')
        choose(g, 'build_offer')
        choose(g, 'build_do')
        self.assertEqual([result['projects'][0]['percent'] for result in r.award_results(g)], [75, 25])
        r.validate(g)

    def test_upgrade_returns_partial_builds_and_preserves_completed_projects(self):
        g = game()
        shared(g, 'School')
        slots = g['projects']['School|1']
        completed = [dict(slot) for slot in slots if slot]
        g.update(version=2)
        upgrade_complete_builds(g)
        self.assertFalse(g['projects'])
        for slot in completed:
            self.assertIn(slot['card'], r.hand(g, slot['contributor']))
        shared(g, 'School', done=True)
        complete_school = g['projects']['School|1'].copy()
        upgrade_complete_builds(g)
        self.assertEqual(g['projects']['School|1'], complete_school)
        r.validate(g)

    def test_alliance_gain_loss_and_third_owner(self):
        for event, expected in [('mine', 0), ('yours', 1)]:
            g = game()
            shared(g, done=True)
            slots = g['projects']['Bakery|1']
            for i, slot in enumerate(slots):
                slot['contributor'] = slot['owner'] = int(i < 3)
            original = [(s['card'], s['contributor']) for s in slots]
            before_scores = r.scores(g)
            r.start_event(g, event)
            if event == 'mine':
                choose(g, 'transfer')
            self.assertEqual(r.owners(slots), {expected})
            self.assertEqual(original, [(s['card'], s['contributor']) for s in slots])
            self.assertEqual(r.scores(g)[expected][0], 4)
            self.assertEqual([s[1:] for s in before_scores], [s[1:] for s in r.scores(g)])
            self.assertFalse(r.removable(g, 0))
            r.validate(g)
        g = game(3)
        shared(g, done=True)
        slots = g['projects']['Bakery|1']
        for i, slot in enumerate(slots):
            slot['owner'] = [0, 1, 1, 2][i]
        r.start_event(g, 'mine')
        choose(g, 'transfer', lambda option: option[2] == 1)
        self.assertEqual(Counter(s['owner'] for s in slots), {0: 3, 2: 1})

    def test_unfinished_skill_loss_removes_transferred_star(self):
        g = game()
        shared(g)
        slots = g['projects']['Bakery|1']
        lost = slots[2]['card']
        r.transfer(g, 'Bakery|1', 0, 1)
        self.assertEqual(slots[2]['owner'], 1)
        r.lose(g, 0, r.removable(g, 0, exact=r.skill(g, lost)))
        self.assertIsNone(slots[2])
        self.assertIn(lost, g['piles'][r.GENERAL])
        self.assertIn(2, g['missing']['Bakery|1'])
        self.assertEqual(sum(s is not None and s['owner'] == 1 for s in slots), 2)
        r.validate(g)

    def test_field_loss_requires_every_owner(self):
        g = game()
        shared(g)
        self.assertEqual(r.event_options(g, 'field_loss'), {'Bakery': [0, 1]})
        r.start_event(g, 'field_loss')
        self.assertEqual(sum(slot is not None for slot in g['projects']['Bakery|1']), 1)
        r.validate(g)
        g = game()
        shared(g, done=True)
        self.assertFalse(r.event_options(g, 'field_loss'))

    def test_global_events_reach_other_players(self):
        for event in ('field_gain', 'skill_gain'):
            g = game(3)
            clear_hands(g)
            g['active'] = 1
            developer_command(g, 'dev_shared', {'field': 'Bakery'})
            if event == 'skill_gain':
                exact = r.skill(g, g['projects']['Bakery|1'][0]['card'])
                if exact != r.skill(g, g['projects']['Bakery|1'][1]['card']):
                    give(g, 2, 'Bakery', exact)
                options = r.event_options(g, 'skill_gain')
                self.assertEqual(options[exact], [1, 2])
                self.assertNotIn('Designing Airplanes', options)
                # Find a deterministic seed whose next variable is Making Batter.
                for counter in range(20):
                    g['rng'] = counter
                    if Random(f"{g['seed']}:{counter}").choice(list(options)) == exact:
                        break
            g.update(active=0, actions=2, phase='landing', queue=[['actions']])
            before = [len(p['hand']) for p in g['players']]
            r.start_event(g, event)
            r.advance(g)
            self.assertIn('Sam', g['prompt']['changes'][0])
            self.assertIn('Mia', g['prompt']['changes'][0])
            self.assertEqual([len(p['hand']) for p in g['players']], [before[0], before[1]+1, before[2]+1])
            choose(g, 'skip')
            self.assertEqual(g['phase'], 'actions')
            r.validate(g)

    def test_eligible_deck_and_surprise(self):
        g = game(1)
        clear_hands(g)
        self.assertEqual(len(g['deck']), len(r.EVENTS))
        self.assertFalse(r.event_options(g, 'mine'))
        self.assertFalse(r.event_options(g, 'oops'))
        g.update(deck=[12, 13, 2, 3], discard=[i for i in range(len(r.EVENTS)) if i not in [12, 13, 2, 3]],
                 queue=[['actions']], phase='landing', actions=2)
        r.start_event(g)
        self.assertEqual(g['event']['title'], 'Slow Day!')
        self.assertEqual(g['actions'], 1)
        self.assertEqual(g['deck'], [12, 13, 2])
        r.advance(g)
        choose(g, 'skip')
        self.assertEqual(g['phase'], 'actions')
        for _ in range(6):
            give(g, 0, r.GENERAL)
        r.start_event(g, 'surprise')
        r.advance(g)
        self.assertEqual(g['prompt']['options'][0][1][0], 'make_room_random')
        choose(g, 'make_room_random')
        self.assertEqual(len(r.hand(g, 0)), 5)
        r.validate(g)
        g = json.loads(json.dumps(g))
        choose(g, 'keep')
        self.assertEqual(len(r.hand(g, 0)), 6)
        choose(g, 'skip')
        r.validate(g)
        r.start_event(g, 'extra_move')
        self.assertEqual(g['actions'], 1)
        self.assertEqual(g['event']['title'], 'Bonus Draw!')

    def test_trade_requests_a_card_from_another_hand_and_requires_consent(self):
        g = game()
        g.update(phase='actions', actions=2)
        original = [p['hand'].copy() for p in g['players']]
        with self.assertRaises(r.RuleError):
            r.command(g, 'request_skill', card=original[0][0])
        r.command(g, 'request_skill', card=original[1][0])
        choose(g, 'consent', lambda op: op[-1] is not None)
        choose(g, 'trade_decline')
        self.assertEqual(original, [p['hand'] for p in g['players']])
        self.assertEqual(g['actions'], 1)
        g.update(actions=2, used_actions=[])
        r.command(g, 'trade')
        choose(g, 'request_skill', lambda op: op[1] == original[1][1])
        choose(g, 'consent', lambda op: op[-1] is not None)
        choose(g, 'trade_do')
        self.assertIn(original[0][0], r.hand(g, 1))
        self.assertIn(original[1][1], r.hand(g, 0))
        self.assertEqual(g['actions'], 1)
        g.update(actions=1, used_actions=[])
        r.command(g, 'trade')
        choose(g, 'gift_target')
        choose(g, 'consent', lambda op: op[-1] is None)
        choose(g, 'trade_decline')
        self.assertEqual(g['actions'], 0)
        self.assertEqual(len(r.hand(g, 1)), 2)
        g.update(active=0, phase='actions', actions=2, used_actions=[])
        r.command(g, 'trade')
        choose(g, 'gift_target')
        choose(g, 'consent', lambda op: op[-1] is None)
        choose(g, 'trade_do')
        self.assertEqual(len(r.hand(g, 1)), 3)
        for _ in range(3):
            give(g, 1, r.GENERAL)
        self.assertFalse(any(option[0] == 'gift_target' for _, option in r.trade_options(g, 0, True)))
        r.validate(g)

    def test_board_swap_is_free_and_has_no_refusal(self):
        g = game()
        g.update(phase='landing', actions=2, queue=[['actions']])
        original = [p['hand'].copy() for p in g['players']]
        r.resolve_square(g, 'Swap Skills')
        choose(g, 'request_skill')
        choose(g, 'consent')
        self.assertEqual(g['actions'], 2)
        self.assertEqual(g['phase'], 'actions')
        self.assertEqual([r.hand(g, 0)[-1], r.hand(g, 1)[-1]], [original[1][0], original[0][0]])
        g = game(1)
        g.update(phase='actions', actions=2)
        before = r.hand(g, 0).copy()
        with self.assertRaises(r.RuleError):
            r.command(g, 'trade')
        self.assertEqual(g['actions'], 2)
        self.assertEqual(before, r.hand(g, 0))
        r.validate(g)

    def test_awards_ties_and_end_only_after_four_fields(self):
        for n in range(1, 5):
            g = game(n)
            self.assertEqual([r.scores(g)[p] for p in range(n)], [[0] * 4 for _ in range(n)])
            self.assertEqual([row['awards'] for row in r.award_results(g)],
                             [[] for _ in range(n)] if n > 1 else [['Project champion']])
        g = game()
        for field in FIELDS[:3]:
            shared(g, field, done=True)
        self.assertNotEqual(g['phase'], 'finished')
        shared(g, FIELDS[-1], done=True)
        self.assertEqual(g['phase'], 'finished')
        r.validate(g)

    def test_random_legal_sequences(self):
        chooser = Random(41)
        for n in range(1, 5):
            g = game(n, f'fuzz-{n}')
            for _ in range(250):
                if g['phase'] == 'finished':
                    break
                if g['phase'] == 'dice':
                    r.command(g, 'dice_continue')
                elif g['prompt']:
                    r.command(g, 'choose', chooser.randrange(len(g['prompt']['options'])), price=1)
                else:
                    r.command(g, chooser.choice([key for key, why in r.controls(g).items() if not why]))
                r.validate(g)


class BrowserRouteTests(unittest.TestCase):
    def test_long_game_setup_saves_four_projects_per_industry(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / 'game.json'
            client = create_app(path).test_client()
            html = client.get('/').get_data(as_text=True)
            self.assertIn('4 projects per industry', html)
            token = search(r'name="token" value="([^"]+)"', html)[1]
            response = client.post('/start', data={'token': token, 'count': 1, 'name0': 'Alex',
                                                   'character0': 'Bee', 'field': FIELDS,
                                                   'game_length': 'full', 'long_projects': 4}, follow_redirects=True)
            self.assertIn('0 / 16 built', response.get_data(as_text=True))
            g = json.loads(path.read_text(encoding='utf-8'))
            self.assertEqual(g['project_target'], 4)
            self.assertEqual(len(g['cards']), 88)
            r.validate(g)

    def test_learning_mode_belongs_to_each_player_and_preserves_the_turn(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / 'game.json'
            g = game()
            g.update(token='test', language='fr')
            path.write_text(json.dumps(g), encoding='utf-8')
            client = create_app(path).test_client()
            response = client.post('/play', data={'token': 'test', 'revision': 0, 'action': 'toggle_learning'},
                                   follow_redirects=True)
            html = response.get_data(as_text=True)
            self.assertIn('Mode apprentissage', html)
            self.assertIn('Lance le dé pour commencer ton tour.', html)
            self.assertIn('Règles et objectif', html)
            saved = json.loads(path.read_text(encoding='utf-8'))
            self.assertTrue(saved['players'][0]['learning'])
            self.assertFalse(saved['players'][1].get('learning'))
            self.assertEqual(saved['phase'], g['phase'])
            for key in ('rng', 'turn', 'actions', 'history', 'projects', 'piles'):
                self.assertEqual(saved[key], g[key])
            saved['active'] = 1
            path.write_text(json.dumps(saved), encoding='utf-8')
            html = client.get('/').get_data(as_text=True)
            self.assertNotIn('Lance le dé pour commencer ton tour.', html)
            saved['active'] = 0
            path.write_text(json.dumps(saved), encoding='utf-8')
            self.assertIn('Lance le dé pour commencer ton tour.', client.get('/').get_data(as_text=True))

    def test_setup_language_is_saved_and_used_through_french_results(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / 'game.json'
            client = create_app(path).test_client()
            english = client.get('/').get_data(as_text=True)
            self.assertIn('flag flag-fr', english)
            self.assertIn('flag flag-en', english)
            self.assertIn('/static/guides/poststori-en.pdf', english)
            self.assertNotIn('/static/guides/poststori-fr.pdf', english)
            self.assertIn('About Tax Season', english)
            self.assertIn('About Trophy Mode', english)
            self.assertIn('See all the ways each player did well', english)
            french = client.get('/language/fr', follow_redirects=True).get_data(as_text=True)
            self.assertIn('<html lang="fr">', french)
            self.assertIn('Partie courte', french)
            self.assertIn('/static/guides/poststori-fr.pdf', french)
            self.assertNotIn('/static/guides/poststori-en.pdf', french)
            self.assertIn('À propos de la saison des impôts', french)
            self.assertIn('Voyez dans quels domaines chacun s’est distingué', french)
            self.assertNotIn('Short Game', french)
            token = search(r'name="token" value="([^"]+)"', french)[1]
            response = client.post('/start', data={'token': token, 'count': 1, 'name0': 'Élie',
                                                   'character0': 'Bee', 'field': FIELDS}, follow_redirects=True)
            board = response.get_data(as_text=True)
            self.assertIn('Au tour de Élie', board)
            self.assertIn('École', board)
            self.assertIn('Historique', board)
            self.assertIn('/static/guides/poststori-fr.pdf', board)
            self.assertNotIn('language-picker', board)
            self.assertNotIn('Game History', board)

            # A fresh browser without the language cookie still opens the same French game.
            resumed = create_app(path).test_client()
            self.assertIn('<html lang="fr">', resumed.get('/').get_data(as_text=True))
            state = json.loads(path.read_text(encoding='utf-8'))
            response = resumed.post('/play', data={'token': state['token'], 'revision': state['revision'],
                                                   'action': 'end_game'}, follow_redirects=True)
            results = response.get_data(as_text=True)
            self.assertIn('Partie arrêtée en cours de jeu', results)
            self.assertIn('Nouvelle partie', results)
            self.assertNotIn('New Game', results)

    def test_how_to_play_files_are_served_as_pdfs(self):
        client = create_app().test_client()
        for language in ('en', 'fr'):
            with client.get(f'/static/guides/poststori-{language}.pdf') as response:
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.mimetype, 'application/pdf')
                self.assertTrue(response.data.startswith(b'%PDF-'))

    def test_purchase_form_survives_an_unaffordable_price_then_accepts(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / 'game.json'
            g = game()
            g.update(token='test', phase='actions', actions=2)
            g['players'][0]['coins'] = 5
            card = r.hand(g, 1)[0]
            path.write_text(json.dumps(g), encoding='utf-8')
            client = create_app(path).test_client()

            def post(action, choice=None, **fields):
                state = json.loads(path.read_text(encoding='utf-8'))
                data = dict(token='test', revision=state['revision'], action=action, **fields)
                if choice:
                    data['choice'] = next(i for i, (_, option) in enumerate(state['prompt']['options'])
                                          if option[0] == choice)
                return client.post('/play', data=data, follow_redirects=True)

            post('request_skill', card=card)
            html = post('choose', 'price_skill_or_star').get_data(as_text=True)
            self.assertIn('name="price" type="number"', html)
            self.assertEqual(post('choose', 'send_purchase', price=6).status_code, 400)
            self.assertEqual(post('choose', 'send_purchase', price=5).status_code, 200)
            self.assertEqual(post('choose', 'purchase_do').status_code, 200)
            state = json.loads(path.read_text(encoding='utf-8'))
            self.assertIn(card, r.hand(state, 0))
            self.assertEqual([p['coins'] for p in state['players']], [0, 5])
            self.assertEqual(state['actions'], 1)

    def test_early_end_shows_prizes_and_then_allows_a_new_game(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / 'game.json'
            g = game()
            g['players'][0].update(coins=5, counters=2)
            g['trophy_mode'] = 'competitive'
            g['token'] = 'test'
            path.write_text(json.dumps(g), encoding='utf-8')
            client = create_app(path).test_client()
            response = client.post('/play', data={'token': 'test', 'revision': 0, 'action': 'end_game'},
                                   follow_redirects=True)
            html = response.get_data(as_text=True)
            self.assertIn('Game ended early', html)
            self.assertIn('Most Coins at the End', html)
            self.assertIn('Best Negotiator', html)
            self.assertIn('New Game', html)
            self.assertFalse(path.exists())

    def test_build_school_shows_eligible_cards_and_missing_requirements(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / 'game.json'
            state = game()
            clear_hands(state)
            for pile, exact in [(r.GENERAL, 'Management Skill'), ('School', 'Teaching'),
                                ('House', 'Building Walls')]:
                give(state, 0, pile, exact)
            state.update(token='test', phase='actions', actions=2)
            r.command(state, 'build')
            choose(state, 'build_target', lambda option: option[1] == 'School|1')
            path.write_text(json.dumps(state), encoding='utf-8')
            html = create_app(path).test_client().get('/').get_data(as_text=True)
            dialog = html.split('role="dialog"', 1)[1]
            self.assertIn('Reading, Writing, Math, Teaching', dialog)
            self.assertIn('Collect all four skills or find a partner', dialog)
            self.assertIn('You have Teaching', dialog)
            self.assertIn('You have Management Skill', dialog)
            self.assertNotIn('Build with', dialog)
            self.assertIn('Money Skill', dialog)
            self.assertIn('1 to find', dialog)
            self.assertNotIn('Building Walls', dialog)
            choose(state, 'build_list')
            choose(state, 'build_target', lambda option: option[1] == 'Bakery|1')
            self.assertTrue(all('Teaching' not in label for label, _ in state['prompt']['options']))

    def test_board_renders_tradeable_hands_and_can_end_early(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / 'game.json'
            state = game()
            state.update(token='test', phase='actions', actions=2)
            path.write_text(json.dumps(state), encoding='utf-8')
            client = create_app(path).test_client()
            html = client.get('/').get_data(as_text=True)
            self.assertIn('Ask Sam for', html)
            self.assertIn('Yes, end this game', html)
            self.assertIn('Square 1 · Neutral', html)
            selected = r.hand(state, 1)[0]
            form = {'token': 'test', 'revision': 0, 'action': 'request_skill', 'card': selected}
            response = client.post('/play', data=form, follow_redirects=True)
            self.assertIn('what will you offer?', response.get_data(as_text=True))
            self.assertTrue(path.exists())
            response = client.post('/play', data={'token': 'test', 'revision': 1, 'action': 'reset'},
                                   follow_redirects=True)
            self.assertIn('Start Game', response.get_data(as_text=True))
            self.assertFalse(path.exists())

    def test_complete_short_game_through_regular_flask_actions(self):
        self.play_game('short', 4, 16)

    def test_complete_full_game_through_regular_flask_actions(self):
        self.play_game('full', 8, 32)

    def play_game(self, mode, goal, stars):
        with TemporaryDirectory() as temp:
            path = Path(temp) / 'game.json'
            # The seed is set at setup. Every later request is an ordinary player action.
            client = create_app(path, True).test_client()
            token = search(r'name="token" value="([^"]+)"', client.get('/').get_data(as_text=True))[1]
            client.post('/start', data={'token': token, 'count': 1, 'name0': 'Alex',
                                        'character0': 'Bee', 'seed': 'full-game', 'field': FIELDS,
                                        'game_length': mode})
            for _ in range(1400):
                g = json.loads(path.read_text(encoding='utf-8'))
                unfinished = {key.split('|')[0] for key in r.project_keys(g)}

                def card_value(card):
                    info = g['cards'][card]
                    hand_types = [g['cards'][c] for c in r.hand(g, 0)]
                    if info['pile'] == r.GENERAL:
                        return 4 if hand_types.count(info) <= 1 else 0
                    if info['pile'] not in unfinished:
                        return 0
                    return 1 + sum(held['pile'] == info['pile'] for held in hand_types)

                data = {'token': g['token'], 'revision': g['revision']}
                if g['prompt']:
                    options = [option for _, option in g['prompt']['options']]
                    action = options[0][0]
                    ordinal = 0
                    if action == 'make_room_random':
                        ordinal = min((i for i, option in enumerate(options) if option[0] == 'make_room_random'),
                                      key=lambda i: card_value(options[i][3]))
                    elif action == 'keep':
                        ordinal = max(range(len(options)), key=lambda i: card_value(options[i][2]))
                    elif action == 'build_target':
                        ordinal = next(i for i, option in enumerate(options)
                                       if option[0] == 'build_target'
                                       and any(entry[1][0] == 'build_do' and entry[1][1] == option[1]
                                               for entry in r.build_options(g, 0)))
                    elif action == 'exchange':
                        ordinal = len(options) - 1
                    data.update(action='choose', choice=ordinal)
                elif g['phase'] == 'roll':
                    data['action'] = 'roll'
                elif g['phase'] == 'dice':
                    data['action'] = 'dice_continue'
                elif not r.controls(g)['build'] and r.build_options(g, 0):
                    data['action'] = 'build'
                elif not r.controls(g)['draw']:
                    data['action'] = 'draw'
                else:
                    data['action'] = 'pass'
                response = client.post('/play', data=data)
                self.assertEqual(response.status_code, 303)
                if not path.exists():
                    break
            self.assertFalse(path.exists(), f"The smoke test stalled after turn {g['turn']} needing {unfinished}. "
                             f"{g['projects']} {g['history'][-12:]}")
            html = client.get('/').get_data(as_text=True)
            self.assertIn(f'You built all {goal} projects!', html)
            self.assertIn(f'{stars // 4 * 36} in stars', html)
            self.assertIn('Project champion', html)
            self.assertIn('Start Game', create_app(path).test_client().get('/').get_data(as_text=True))

    def test_flask_setup_board_and_restore_pending_choice(self):
        with TemporaryDirectory() as temp:
            path = Path(temp) / 'game.json'
            client = create_app(path, True).test_client()
            html = client.get('/').get_data(as_text=True)
            token = search(r'name="token" value="([^"]+)"', html)[1]
            response = client.post('/start', data={'token': token, 'count': 1, 'name0': 'Alex',
                                                   'character0': 'Bee', 'seed': 'route', 'field': FIELDS},
                                   follow_redirects=True)
            self.assertEqual(response.status_code, 200)
            html = response.get_data(as_text=True)
            self.assertEqual(html.count('aria-label="Square '), 36)
            self.assertIn('Roll first.', html)
            state = json.loads(path.read_text(encoding='utf-8'))
            form = {'token': state['token'], 'revision': 0, 'action': 'dev_event', 'event': 'lucky'}
            client.post('/play', data=form, follow_redirects=True)
            client = create_app(path).test_client()
            self.assertIn('Lucky You!', client.get('/').get_data(as_text=True))
            state = json.loads(path.read_text(encoding='utf-8'))
            form.update(revision=state['revision'], action='choose', choice=0)
            for _ in range(2):
                client.post('/play', data=form, follow_redirects=True)
            state = json.loads(path.read_text(encoding='utf-8'))
            self.assertEqual(len(r.hand(state, 0)), 3)
            self.assertEqual(state['revision'], 2)
            self.assertIn('Lucky You!', client.get('/').get_data(as_text=True))
            r.validate(state)
