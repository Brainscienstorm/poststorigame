import json
from fractions import Fraction
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import game as rules
import star_finances
from app import create_app
from test_economy import bank_loan
from test_game import choose, game, shared


class StarStatementTests(TestCase):
    def test_costs_gains_and_fractional_repairs_balance_against_cash(self):
        state = bank_loan()
        slots = state['projects']['Bakery|1']
        rules.pay_players(state)
        state['players'][0]['coins'] = 4
        rules.start_event(state, 'minor_maintenance')
        rules.advance(state)
        self.assertEqual(state['players'][0]['coins'], 0)
        result = star_finances.project_view(state, slots)
        share = result['shares'][0]
        self.assertEqual((share['costs'], share['gains'], share['net'], share['rate']), (16, 6, -10, 6))
        by_category = result['stars'][2]['current']['expenses']
        self.assertEqual(by_category, {'Building cost': Fraction(-5, 2),
                                      'Share of loan fee': Fraction(-1, 2), 'Repairs': Fraction(-1)})
        state.update(tax_season=True, active=0)
        state['players'][0]['coins'] = 60
        rules.collect_tax(state)
        self.assertEqual(star_finances.project_view(state, slots)['shares'][0]['costs'], 16)

    def test_sale_offer_names_exact_star_and_keeps_previous_owners_history(self):
        state = game()
        shared(state, done=True)
        state.update(token='statement', phase='actions', actions=2)
        state['players'][0]['coins'] = 8
        key = 'Bakery|1'
        slots = state['projects'][key]
        earlier, offered = [slot for slot in slots if slot['owner'] == 1]
        for slot in slots:
            star_finances.start(state, slot, 'Construction')
        rules.pay_players(state)
        rules.command(state, 'trade')
        choose(state, 'price_skill_or_star', lambda option: option[3:] == ['star', [key, offered['card']]])
        choose(state, 'send_purchase', price=5)
        self.assertEqual(state['prompt']['star_offer'], [key, offered['card']])
        self.assertIn(rules.skill(state, offered['card']), state['prompt']['detail'])

        with TemporaryDirectory() as folder:
            path = Path(folder) / 'game.json'
            path.write_text(json.dumps(state), encoding='utf-8')
            client = create_app(path).test_client()
            board = client.get('/').get_data(as_text=True)
            self.assertIn('View this star', board)
            self.assertIn('View project statement', board)
            self.assertIn('Net return so far', board)
            self.assertEqual(json.loads(path.read_text(encoding='utf-8')), state)

        choose(state, 'purchase_do')
        self.assertEqual(earlier['owner'], 1)
        self.assertEqual(offered['owner'], 0)
        record = star_finances.view(state, offered)
        rate = record['rate']
        self.assertEqual(record['current']['gains'], 0)
        self.assertEqual(record['current']['costs'], 5)
        self.assertEqual(record['previous'][0]['gains'], 5 + rate)
        rules.pay_players(state)
        self.assertEqual(star_finances.view(state, offered)['current']['gains'], rate)

    def test_earlier_games_show_partial_statements_without_invented_costs(self):
        state = game()
        shared(state, done=True)
        star = state['projects']['Bakery|1'][0]
        record = star_finances.view(state, star)['current']
        self.assertTrue(record['opening'])
        self.assertEqual((record['costs'], record['gains']), (0, 0))
