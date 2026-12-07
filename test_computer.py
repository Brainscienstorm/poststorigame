import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from app import create_app
from computer import computer_move
from test_game import FIELDS, game, give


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
            self.assertIn('computer-playback.js', board)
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
