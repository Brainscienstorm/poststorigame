import json
import unittest
from pathlib import Path
from random import Random
from tempfile import TemporaryDirectory
from unittest.mock import patch

import economy
import game as rules
from app import create_app
from computer import computer_move, apply_computer_move
from localization import localized_message
from test_game import build, choose, clear_hands, game, give, shared


def construction(players=2):
    state = game(players)
    clear_hands(state)
    state.update(real_world_costs=True, actions=2, phase='actions')
    for skill in rules.FIELDS['Bakery'][1:3]:
        give(state, 0, 'Bakery', skill)
    for skill in rules.GENERAL_TYPES:
        give(state, 0, rules.GENERAL, skill)
    build(state, 'Bakery|1', 4)
    return state


def bank_loan(players=2):
    state = construction(players)
    choose(state, 'economy_bank_review', lambda option: option[3] == 3)
    choose(state, 'economy_agree')
    while state['prompt'] and state['prompt']['title'] == 'Payment notice':
        choose(state, 'skip')
    return state


def due(state, borrower_coins):
    while state['prompt'] and state['prompt']['title'] == 'Payment notice':
        choose(state, 'skip')
    state.update(phase='roll', round=state['loans'][0]['due'], prompt=None)
    state['players'][0]['coins'] = borrower_coins
    economy.advance(state)


def send_peer_offer(state, values):
    choose(state, 'economy_peer')
    choose(state, 'economy_peer_review', loan_terms=values)
    choose(state, 'economy_peer_send')


class EconomyTests(unittest.TestCase):
    def test_localized_loan_form_finances_and_results_through_flask(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / 'economy.json'
            state = game()
            state.update(real_world_costs=True, phase='actions', actions=2, language='fr', token='loan-test')
            state['players'][1]['coins'] = 10
            rules.command(state, 'trade')
            choose(state, 'economy_peer')
            path.write_text(json.dumps(state), encoding='utf-8')
            client = create_app(path).test_client()
            def post(**changes):
                current = json.loads(path.read_text(encoding='utf-8'))
                data = dict(token='loan-test', revision=current['revision'], action='choose', choice=0)
                self.assertEqual(client.post('/play', data=data | changes).status_code, 303)

            board = client.get('/').get_data(as_text=True)
            self.assertIn('Montant emprunté', board)
            post(loan_amount=7, loan_fee=2, loan_rounds=5)
            self.assertIn('4 paiements de 2', client.get('/').get_data(as_text=True))
            post()
            post()
            board = client.get('/').get_data(as_text=True)
            self.assertIn('Dettes envers les joueurs', board)
            self.assertIn('Prêts accordés aux joueurs', board)
            post(action='end_game')
            results = client.get('/').get_data(as_text=True)
            self.assertIn('Patrimoine net le plus élevé', results)
            self.assertIn('9 à rembourser', results)

    def test_shared_build_borrower_gets_a_turn_before_first_payment(self):
        state = game()
        clear_hands(state)
        state.update(real_world_costs=True, active=1, first=0, round=1, phase='actions', actions=2)
        cards = [give(state, 1, 'Bakery', skill) for skill in rules.FIELDS['Bakery'][1:3]]
        cards.extend(give(state, p, rules.GENERAL, skill) for p, skill in zip((1, 0), rules.GENERAL_TYPES))
        state['players'][1]['coins'] = 6
        rules.complete_build(state, 'Bakery|1', list(enumerate(cards)), 0)
        choose(state, 'economy_cash')
        choose(state, 'economy_bank_review', lambda option: option[3] == 3)
        choose(state, 'economy_agree')
        while state['prompt']:
            choose(state, 'skip')

        rules.command(state, 'pass')
        self.assertEqual((state['round'], state['active']), (2, 0))
        self.assertIsNone(state['prompt'])
        self.assertEqual(state['loans'][0]['remaining'], 12)
        for _ in range(2):
            with patch.object(rules, 'rng', return_value=Random(2)):
                rules.command(state, 'roll')
            rules.command(state, 'pass')
        self.assertEqual(state['round'], 3)
        self.assertEqual(state['loans'][0]['remaining'], 8)
        self.assertEqual(state['prompt']['actor'], 0)

    def test_income_from_free_and_deployed_general_skills(self):
        state = game()
        shared(state, done=True)
        give(state, 0, rules.GENERAL, 'Money Skill')
        give(state, 1, 'House')
        rules.pay_players(state)
        for player, payday in enumerate(state['payday']):
            slots = state['projects']['Bakery|1']
            expected = 1 + sum(1 + (i >= 2) for i, slot in enumerate(slots) if slot['owner'] == player)
            self.assertEqual(payday['amount'], expected + (player == 0))

    def test_bank_charges_build_and_services_a_whole_coin_payment(self):
        state = bank_loan()
        self.assertEqual(state['players'][0]['coins'], 0)
        self.assertEqual(state['loans'][0]['remaining'], 12)
        self.assertEqual(state['loans'][0]['schedule'], [[4, 3]])
        payout = next(row['text'] for row in state['history'] if 'Bank paid 10 coins' in row['text'])
        self.assertIn('Banque a payé 10', localized_message('fr', payout))
        due(state, 8)
        self.assertEqual(state['players'][0]['coins'], 4)
        self.assertEqual(state['loans'][0]['remaining'], 8)
        self.assertIn('Alex paid 4 coins to Bank for loan on Bakery', state['prompt']['detail'])
        choose(state, 'skip')
        self.assertEqual(state['players'][0]['coins'], 4)
        rules.validate(state)

    def test_lender_counteroffers_and_chooses_the_project_after_default(self):
        state = construction()
        state['players'][1]['coins'] = 15
        economy.finance_next(state)
        send_peer_offer(state, [11, 1, 4])
        self.assertEqual(state['prompt']['actor'], 1)
        choose(state, 'economy_counter_draft')
        self.assertEqual(state['prompt']['actor'], 1)
        choose(state, 'economy_peer_review', loan_terms=[10, 2, 3])
        choose(state, 'economy_peer_send')
        self.assertEqual(state['prompt']['actor'], 0)
        self.assertNotIn('economy_counter_draft', [option[0] for _, option in state['prompt']['options']])
        choose(state, 'economy_peer_agree')
        loan = state['loans'][0]
        self.assertEqual((loan['lender'], loan['remaining']), (1, 12))
        self.assertEqual(state['players'][1]['coins'], 5)
        due(state, 4)
        self.assertEqual(state['players'][1]['coins'], 9)
        due(state, 0)
        choose(state, 'economy_extension')
        choose(state, 'economy_default')
        self.assertEqual(state['prompt']['actor'], 1)
        choose(state, 'economy_take_star', lambda option: option[1] == 'Bakery|1')
        self.assertEqual(sum(slot['owner'] == 1 for slot in state['projects']['Bakery|1']), 1)
        self.assertEqual(state['loans'], [])
        rules.validate(state)

    def test_back_from_loan_review_preserves_options_and_sends_nothing(self):
        state = construction()
        state['players'][1]['coins'] = 15
        economy.finance_next(state)
        choose(state, 'economy_peer')
        self.assertEqual(state['prompt']['actor'], 0)
        choose(state, 'economy_finance_back')
        self.assertFalse(state['financing']['asked'])
        self.assertEqual(state['players'][0]['offers'], 0)
        choose(state, 'economy_bank_review')
        choose(state, 'economy_finance_back')
        send_peer_offer(state, [10, 1, 4])
        choose(state, 'economy_counter_draft')
        choose(state, 'economy_peer_response')
        self.assertEqual(state['prompt']['actor'], 1)
        choose(state, 'economy_finance_back')
        choose(state, 'economy_cancel')
        self.assertEqual([p['coins'] for p in state['players']], [0, 15])
        self.assertFalse(state.get('loans'))
        self.assertFalse(state['projects'])
        self.assertEqual(state['actions'], 2)

    def test_bank_auction_rotates_and_only_winner_pays(self):
        state = bank_loan(3)
        state['players'][1]['coins'] = 9
        state['players'][2]['coins'] = 8
        due(state, 4)
        due(state, 4)
        due(state, 0)
        choose(state, 'economy_default')
        collateral = state['bank_stars'][0]
        self.assertEqual(collateral['minimum'], 6)
        self.assertEqual(len(economy.lot_slots(state, collateral)), 4)
        self.assertTrue(all(slot['owner'] == economy.BANK for slot in economy.lot_slots(state, collateral)))
        choose(state, 'skip')
        self.assertIsNone(state['prompt'])
        state['turn'] += 1
        economy.advance(state)
        self.assertEqual(state['prompt']['actor'], 1)
        choose(state, 'economy_bid', price=6)
        self.assertEqual(state['prompt']['actor'], 2)
        choose(state, 'economy_bid', price=7)
        choose(state, 'economy_pass_bid')
        self.assertTrue(all(slot['owner'] == 2 for slot in economy.lot_slots(state, collateral)))
        self.assertEqual([p['coins'] for p in state['players']], [0, 9, 1])
        self.assertFalse(state['bank_stars'])
        rules.validate(state)

    def test_variable_schedule_finances_and_three_extensions_before_leaving(self):
        state = game(3)
        state.update(real_world_costs=True, actions=2, phase='actions', first=0)
        state['players'][1]['coins'] = 10
        state['players'][0]['repaid_projects'] = ['School|1']
        rules.command(state, 'trade')
        send_peer_offer(state, [7, 2, 5])
        self.assertEqual(state['prompt']['loan_summary']['schedule'], [[2, 4], [1, 1]])
        choose(state, 'economy_peer_agree')
        self.assertEqual([p['coins'] for p in state['players']], [7, 3, 0])
        debt = economy.statement(state, 0)['Owed to players'][0]
        credit = economy.statement(state, 1)['Lent to players'][0]
        self.assertEqual((debt['remaining'], debt['fee'], credit['rounds']), (9, 2, 5))
        for used in range(1, 4):
            due(state, 0)
            choose(state, 'economy_extension')
            choose(state, 'economy_extend')
            self.assertEqual(state['loans'][0]['extensions'], used)
        due(state, 0)
        self.assertNotIn('economy_extension', [option[0] for _, option in state['prompt']['options']])
        choose(state, 'economy_default')
        self.assertTrue(state['players'][0]['left'])
        self.assertEqual((state['first'], state['active']), (1, 1))
        self.assertIn('Best Risk Taker', rules.award_results(state)[0]['awards'])
        choose(state, 'skip')
        self.assertIsNone(state['prompt'])
        rules.validate(state)

    def test_city_tax_bank_loan_pledges_one_star_and_coowner_can_buy_first(self):
        state = game()
        shared(state, done=True)
        state['players'][1]['coins'] = 15
        rules.start_event(state, 'city_tax')
        rules.advance(state)
        self.assertEqual(state['prompt']['bill_summary'], {'due': 10, 'cash': 0})
        choose(state, 'economy_bank_collateral')
        choose(state, 'economy_bank_terms')
        choose(state, 'economy_bank_contract')
        choose(state, 'economy_bank_fund')
        self.assertEqual(state['players'][0]['coins'], 0)
        card, = state['loans'][0]['collateral']
        self.assertTrue(economy.pledged(state, card))
        choose(state, 'skip')
        due(state, 4)
        due(state, 4)
        due(state, 0)
        choose(state, 'economy_default')
        choose(state, 'skip')
        state['turn'] += 1
        economy.advance(state)
        self.assertEqual(state['prompt']['actor'], 1)
        self.assertEqual(state['prompt']['auction_summary'], {'stars': 1, 'minimum': 6})
        choose(state, 'economy_priority_buy')
        self.assertEqual(state['players'][1]['coins'], 9)
        self.assertEqual([slot['owner'] for slot in state['projects']['Bakery|1']].count(0), 1)
        rules.validate(state)

    def test_bill_can_be_paid_by_selling_a_star_to_another_player(self):
        state = game()
        shared(state, done=True)
        state['players'][1]['coins'] = 10
        rules.start_event(state, 'city_tax')
        rules.advance(state)
        choose(state, 'economy_bill_sale')
        choose(state, 'economy_bill_price')
        choose(state, 'economy_bill_offer', price=10)
        self.assertEqual(state['prompt']['actor'], 1)
        choose(state, 'economy_bill_buy')
        self.assertEqual([p['coins'] for p in state['players']], [0, 0])
        self.assertNotIn('life_bill', state)
        self.assertFalse(state.get('loans'))
        rules.validate(state)

    def test_full_repayment_records_a_financed_project_for_the_trophy(self):
        state = bank_loan()
        for _ in range(3):
            due(state, 4)
        self.assertFalse(state['loans'])
        self.assertEqual(state['players'][0]['repaid_projects'], ['Bakery|1'])
        self.assertIn('Best Risk Taker', rules.award_results(state)[0]['awards'])

    def test_net_worth_values_each_star_at_six_rounds_and_accounts_for_debt(self):
        state = bank_loan()
        result = rules.award_results(state)[0]
        self.assertEqual(result['finances'], dict(cash=0, stars=36, owed=12, receivable=0))
        self.assertEqual(result['scores'][0], 24)
        self.assertIn('Highest Net Worth', result['awards'])
        state['loans'][0]['lender'] = 1
        lender = rules.award_results(state)[1]
        self.assertEqual(lender['finances']['receivable'], 12)
        self.assertEqual(lender['scores'][0], 12)

    def test_shared_build_splits_cost_and_cancel_does_not_pay_or_borrow(self):
        state = game()
        clear_hands(state)
        state.update(real_world_costs=True, actions=2, phase='actions')
        cards = [give(state, 0, 'Bakery', skill) for skill in rules.FIELDS['Bakery'][1:3]]
        cards.extend(give(state, p, rules.GENERAL, skill) for p, skill in enumerate(rules.GENERAL_TYPES))
        rules.complete_build(state, 'Bakery|1', list(enumerate(cards)), 1)
        self.assertEqual([row[:2] for row in state['financing']['charges']], [[0, 6], [1, 2]])
        choose(state, 'economy_bank_review')
        choose(state, 'economy_agree')
        choose(state, 'economy_cancel')
        self.assertFalse(state.get('loans'))
        self.assertFalse(state['projects'])
        self.assertEqual([p['coins'] for p in state['players']], [0, 0])
        self.assertEqual(state['actions'], 2)
        rules.validate(state)

    def test_all_computers_can_finish_with_real_world_costs(self):
        for seed in range(12):
            state = game(4, str(seed))
            state['real_world_costs'] = True
            for p, player in enumerate(state['players']):
                player.update(computer=p % 3 + 1, computer_style=(p + seed) % 5 - 2)
            for _ in range(1600):
                move = computer_move(state)
                if move is None:
                    self.assertEqual(state['phase'], 'finished')
                    break
                apply_computer_move(state, move)
                state['revision'] += 1
                rules.validate(state)
            else:
                self.fail(f'Game did not finish for seed {seed}: {state["history"][-3:]}')
