"""Backend-only, cumulative pilot budget guard. No OpenAI requests here."""
import json
import os
import urllib.parse
import urllib.request
from decimal import Decimal


class BudgetDenied(RuntimeError):
    pass


class BudgetController:
    def __init__(self):
        self.url = os.environ['SUPABASE_URL'].strip().rstrip('/')
        self.key = os.environ['SUPABASE_SECRET_KEY'].strip()
        parsed = urllib.parse.urlparse(self.url)
        if (parsed.scheme != 'https' or not parsed.hostname or
                not parsed.hostname.endswith('.supabase.co') or parsed.username or
                parsed.password or parsed.port or parsed.path or parsed.query or parsed.fragment or
                not self.key.startswith('sb_secret_')):
            raise ValueError('Invalid Supabase configuration')

    def _request(self, path, payload=None):
        req = urllib.request.Request(self.url + '/rest/v1/' + path,
            headers={'apikey': self.key, 'Content-Type': 'application/json'},
            data=None if payload is None else json.dumps(payload).encode(),
            method='GET' if payload is None else 'POST')
        with urllib.request.urlopen(req, timeout=30) as result:
            return json.load(result)

    def reserve(self, agent_id, provider, model, max_cost_usd):
        amount = Decimal(str(max_cost_usd))
        if not amount.is_finite() or amount <= 0:
            raise BudgetDenied('Invalid cost bound')
        result = self._request('rpc/reserve_agent_budget', {
            'p_agent_id': agent_id, 'p_provider': provider, 'p_model': model,
            'p_max_cost_usd': str(amount)})
        if result.get('allowed') is not True or not result.get('reservation_id'):
            raise BudgetDenied(result.get('reason', 'No reservation'))
        return result

    def settle(self, reservation_id, estimated_cost_usd, input_tokens, output_tokens, tool_calls):
        amount = Decimal(str(estimated_cost_usd))
        if not amount.is_finite() or amount < 0:
            raise ValueError('Invalid settlement cost; reservation retained')
        result = self._request('rpc/settle_agent_budget', {
            'p_reservation_id': reservation_id, 'p_actual_cost_usd': str(amount),
            'p_input_tokens': input_tokens, 'p_output_tokens': output_tokens,
            'p_tool_calls': tool_calls})
        if result.get('settled') is not True:
            raise RuntimeError('Settlement not confirmed')
        return result

    def run_guarded(self, *, agent_id, provider, model, max_cost_usd, invoke, measure):
        """invoke makes ONE bounded request, without automatic retries.
        measure returns conservative cost estimate, input/output tokens, tool count.
        Any failure leaves the reservation in place for manual reconciliation.
        """
        reservation = self.reserve(agent_id, provider, model, max_cost_usd)
        response = invoke()
        cost, inputs, outputs, tools = measure(response)
        settlement = self.settle(reservation['reservation_id'], cost, inputs, outputs, tools)
        if settlement.get('exceeded_reservation'):
            raise BudgetDenied('Actual estimated cost exceeded the reservation; investigate before continuing')
        return response, reservation, settlement


def smoke_test():
    controller = BudgetController()
    rows = controller._request('agent_budgets?select=agent_id,limit_usd,warning_fraction,approved')
    budgets = {row['agent_id']: row for row in rows}
    assert {'university_research', 'agent_02'} <= budgets.keys()
    assert Decimal(str(budgets['university_research']['limit_usd'])) == Decimal('5')
    assert Decimal(str(budgets['university_research']['warning_fraction'])) == Decimal('0.8')
    assert all(not budgets[a]['approved'] for a in ('university_research', 'agent_02'))
    # Invalid amount is rejected in database before any mutation.
    rejected = controller._request('rpc/reserve_agent_budget', {
        'p_agent_id': 'university_research', 'p_provider': 'test', 'p_model': 'test', 'p_max_cost_usd': '0'})
    assert rejected == {'allowed': False, 'reason': 'invalid_amount'}
    # Both agents are currently unapproved; no reservations can be made.
    for agent in ('university_research', 'agent_02'):
        try:
            controller.reserve(agent, 'test', 'test', '0.01')
        except BudgetDenied as exc:
            assert str(exc) == 'not_approved_or_disabled'
        else:
            raise AssertionError('Unapproved agent obtained reservation')
    print('PASS: budget settings read; invalid amount and unapproved agents rejected')
    print('BUDGET CONTROLLER TEST PASSED | No OpenAI requests')


if __name__ == '__main__':
    smoke_test()
