import unittest
from fractions import Fraction

import game as rules
import star_finances
from computer import forecast_rounds, repeated_offer
from test_game import choose, game, shared


class BuyoutTests(unittest.TestCase):
    def scenario(self):
        state = game(3)
        shared(state, done=True)
        state.update(active=2, actions=2, phase='actions')
        state['players'][2]['coins'] = 24
        return state

    def test_outsider_buys_out_one_owner_after_price_counter(self):
        state = self.scenario()
        key = 'Bakery|1'
        slots = state['projects'][key]
        selected = [slot for slot in slots if slot['owner'] == 1]
        preserved = [slot for slot in slots if slot['owner'] == 0]
        state['players'][1]['learning'] = True
        rules.command(state, 'trade')
        choose(state, 'buyout_menu', lambda o: o[2] == 1)
        choose(state, 'ask_buyout_price')
        self.assertIn('draft_buyout_quote', rules.learning_options(state, rules.controls(state))['prompt_actions'])
        choose(state, 'draft_buyout_quote')
        choose(state, 'send_buyout_quote', price=15)
        choose(state, 'draft_buyer_counter')
        choose(state, 'send_buyer_counter', price=11)
        self.assertEqual(state['prompt']['actor'], 1)
        self.assertEqual({action[0] for _, action in state['prompt']['options']}, {'purchase_do', 'decline_purchase'})
        choose(state, 'purchase_do')
        self.assertTrue(all(slot['owner'] == 2 for slot in selected))
        self.assertTrue(all(slot['owner'] == 0 for slot in preserved))
        self.assertEqual(state['players'][2]['coins'], 13)
        self.assertEqual(state['players'][1]['coins'], 11)
        self.assertEqual(star_finances.view(state, selected[0])['current']['costs'], Fraction(11, 2))
        self.assertTrue(rules.controls(state)['trade'])
        rules.validate(state)

    def test_outsider_share_rejection_is_remembered(self):
        state = self.scenario()
        state['players'][2]['computer'] = 3
        rules.command(state, 'trade')
        choose(state, 'price_skill_or_star', lambda o: o[3] == 'star')
        item = state['prompt']['star_offer']
        seller = state['prompt']['options'][0][1][2]
        choose(state, 'send_purchase', price=8)
        choose(state, 'decline_purchase')
        self.assertTrue(repeated_offer(state, 2, seller, 'star', item, 8))
        self.assertFalse(repeated_offer(state, 2, seller, 'star', item, 9))

    def test_forecast_shrinks_and_difficulty_reverses_buy_sell_bias(self):
        state = game()
        state.update(project_target=2)
        self.assertEqual(forecast_rounds(state, 3), 16)
        self.assertEqual(forecast_rounds(state, 3, selling=True), 20)
        self.assertEqual(forecast_rounds(state, 1), 20)
        shared(state, done=True)
        self.assertEqual(forecast_rounds(state, 3), 14)
