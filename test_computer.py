import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from app import create_app
from computer import GOALS, PRESETS, computer_move, incoming_skill_value, star_buy_value
import game as rules
from test_game import FIELDS, clear_hands, game, give, shared


class ComputerPlaybackTests(TestCase):
    def test_one_post_advances_one_visible_move(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'game.json'
            client = create_app(path, developer=True).test_client()
            setup = client.get('/').get_data(as_text=True)
            token = re.search(r'name="token" value="([^"]+)"', setup)[1]
            response = client.post('/start', data={
                'token': token, 'count': 2, 'name0': 'Alex', 'character0': 'Bee',
                'computer1': 'Cindy', 'computer_style1': -2, 'character1': 'Bee',
                'field': FIELDS, 'seed': 'playback',
            })
            self.assertEqual(response.status_code, 303)
            g = json.loads(path.read_text(encoding='utf-8'))
            self.assertEqual(g['players'][1]['computer_style'], -2)
            g.update(active=1, phase='roll')
            path.write_text(json.dumps(g), encoding='utf-8')
            board = client.get('/').get_data(as_text=True)
            self.assertIn('value="roll" class="cpu-selected"', board)
            self.assertEqual(board.count('value="computer_step"'), 1)
            self.assertIn('computer-playback.js', board)
            self.assertNotIn('class="computer-continue"', board)
            self.assertEqual(json.loads(path.read_text(encoding='utf-8')), g)
            data = dict(token=g['token'], revision=g['revision'], action='computer_step')
            self.assertEqual(client.post('/play', data=data).status_code, 303)
            after = json.loads(path.read_text(encoding='utf-8'))
            self.assertEqual(after['revision'], g['revision'] + 1)
            self.assertTrue(after['movement'])
            self.assertEqual(sum(row['kind'] == 'roll' for row in after['history']), 1)
            client.post('/play', data=data)
            self.assertEqual(json.loads(path.read_text(encoding='utf-8')), after)

    def test_human_response_stops_computer(self):
        g = game()
        g['players'][0]['computer'] = 1
        g['prompt'] = {'actor': 1}
        self.assertIsNone(computer_move(g))

    def test_computer_does_not_borrow_while_looking_for_a_skill(self):
        g = game()
        g.update(real_world_costs=True, phase='actions', actions=2)
        g['players'][0].update(computer=3, coins=1)
        g['players'][1]['coins'] = 10
        rules.command(g, 'trade')
        self.assertIn('economy_peer', [option[0] for _, option in g['prompt']['options']])
        move = computer_move(g)
        self.assertEqual(g['prompt']['options'][move['index']][1][0], 'request_skill')

    def test_computer_considers_a_loan_for_an_immediate_build(self):
        from test_economy import construction

        g = construction()
        g['players'][0]['computer'] = 3
        g['players'][1]['coins'] = 1
        import economy
        economy.finance_next(g)
        move = computer_move(g)
        option = g['prompt']['options'][move['index']][1]
        self.assertEqual(option[0], 'economy_bank_review')
        self.assertEqual(option[3:], [3, 4])

    def test_revealed_computer_card_waits_for_continue(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'game.json'
            client = create_app(path).test_client()
            g = game()
            g.update(active=1, phase='actions', actions=2, token='test')
            g['players'][1]['computer'] = 1
            card = g['piles'][rules.GENERAL].pop()
            rules.reveal(g, 1, card)
            path.write_text(json.dumps(g), encoding='utf-8')
            for _ in range(2):
                board = client.get('/').get_data(as_text=True)
                self.assertIn('class="revealed-card"', board)
                self.assertEqual(board.count('value="computer_step"'), 1)
                self.assertIn('class="computer-continue"', board)
                self.assertNotIn('computer-playback.js', board)
                self.assertEqual(json.loads(path.read_text(encoding='utf-8')), g)
            response = client.post('/play', data=dict(token='test', revision=g['revision'],
                                                     action='computer_step'))
            self.assertEqual(response.status_code, 303)
            self.assertNotIn('class="revealed-card"', client.get('/').get_data(as_text=True))

    def test_style_changes_whether_cpu_accepts_a_trade(self):
        g = game()
        g['players'][1]['computer'] = 3
        offered = give(g, 0, 'General Skills', 'Money Skill')
        requested = give(g, 1, 'General Skills', 'Management Skill')
        g['players'][0]['hand'] = [offered]
        g['players'][1]['hand'] = [requested]
        g['prompt'] = {'actor': 1, 'options': [
            ['Accept', ['trade_do', 0, 1, offered, requested]],
            ['Decline', ['trade_decline', 1]],
        ]}
        g['players'][1]['computer_style'] = -2
        self.assertEqual(computer_move(g)['label'], 'Accept')
        g['players'][1]['computer_style'] = 2
        self.assertEqual(computer_move(g)['label'], 'Decline')


class ComputerStrategyTests(TestCase):
    def test_every_difficulty_has_all_three_goals(self):
        self.assertEqual(set(PRESETS), set(GOALS))
        for difficulty in (1, 2, 3):
            self.assertCountEqual([GOALS[name] for name, level in PRESETS.items() if level == difficulty],
                                  ['coins', 'net_worth', 'terms'])

    def test_jordan_counters_a_deal_jared_accepts(self):
        g = game()
        shared(g, done=True)
        key = 'Bakery|1'
        slot = next(slot for slot in g['projects'][key]
                    if slot['owner'] == 1 and g['cards'][slot['card']]['pile'] != rules.GENERAL)
        terms = [0, 1, 'star', [key, slot['card']], 6]
        g['players'][0]['coins'] = 10
        g['players'][1].update(name='Jared', computer=3, computer_style=0)
        g['prompt'] = {'actor': 1, 'options': [
            ['Accept', ['purchase_do', *terms]],
            ['Counter with a price', ['purchase_counter_price', *terms]],
            ['Decline', ['trade_decline', 1]],
        ]}
        self.assertEqual(computer_move(g)['label'], 'Accept')
        g['players'][1]['name'] = 'Jordan'
        self.assertEqual(computer_move(g)['label'], 'Counter with a price')
        g['players'][1]['computer_style'] = -2
        self.assertEqual(computer_move(g)['label'], 'Accept')

    def test_quinn_values_income_from_a_star_more_than_jared(self):
        g = game()
        shared(g, done=True)
        key = 'Bakery|1'
        slot = next(slot for slot in g['projects'][key] if g['cards'][slot['card']]['pile'] == rules.GENERAL)
        buyer = 1 - slot['owner']
        seller = slot['owner']
        g['players'][buyer].update(name='Jared', computer=3, coins=24)
        item = [key, slot['card']]
        price = star_buy_value(g, buyer, item, 3) + 1
        g['prompt'] = {'actor': buyer, 'options': [
            ['Accept', ['purchase_do', buyer, seller, 'star', item, price]],
            ['Decline', ['trade_decline', buyer]],
        ]}
        self.assertEqual(computer_move(g)['label'], 'Decline')
        g['players'][buyer]['name'] = 'Quinn'
        self.assertEqual(computer_move(g)['label'], 'Accept')

    def test_higher_difficulty_recognizes_a_skill_that_unlocks_a_build(self):
        g = game()
        clear_hands(g)
        for exact in rules.FIELDS['Bakery'][1:3]:
            give(g, 0, 'Bakery', exact)
        give(g, 0, rules.GENERAL, 'Money Skill')
        needed = give(g, 1, rules.GENERAL, 'Management Skill')
        self.assertEqual([incoming_skill_value(g, 0, needed, d) for d in (1, 2, 3)], [5, 6, 7])
