-- Budget controller: cumulative pilot budget, no monthly reset.
-- Existing unknown costs block new reservations. Unresolved reservations remain charged.
BEGIN;
ALTER TABLE public.api_usage ADD COLUMN IF NOT EXISTS budget_state text NOT NULL DEFAULT 'settled' CHECK (budget_state IN ('reserved','settled'));

CREATE OR REPLACE FUNCTION public.reserve_agent_budget(p_agent_id text, p_provider text, p_model text, p_max_cost_usd numeric)
RETURNS jsonb LANGUAGE plpgsql SECURITY INVOKER SET search_path = pg_catalog, public AS $$
DECLARE
  b public.agent_budgets%ROWTYPE;
  spent numeric;
  amount numeric;
  reservation uuid;
BEGIN
  IF p_max_cost_usd IS NULL OR p_max_cost_usd <= 0 OR p_max_cost_usd > 1000000 THEN
    RETURN jsonb_build_object('allowed',false,'reason','invalid_amount');
  END IF;
  amount := ceil(p_max_cost_usd * 100000000) / 100000000;
  SELECT * INTO b FROM public.agent_budgets WHERE agent_id = p_agent_id FOR UPDATE;
  IF NOT FOUND THEN RETURN jsonb_build_object('allowed',false,'reason','missing_budget'); END IF;
  IF NOT b.approved OR NOT EXISTS (SELECT 1 FROM public.agents WHERE id = p_agent_id AND enabled) THEN
    RETURN jsonb_build_object('allowed',false,'reason','not_approved_or_disabled');
  END IF;
  IF EXISTS (SELECT 1 FROM public.api_usage WHERE agent_id = p_agent_id AND cost_usd IS NULL) THEN
    RETURN jsonb_build_object('allowed',false,'reason','unknown_prior_cost');
  END IF;
  SELECT coalesce(sum(cost_usd),0) INTO spent FROM public.api_usage WHERE agent_id = p_agent_id;
  IF spent + amount > b.limit_usd THEN
    RETURN jsonb_build_object('allowed',false,'reason','budget_exceeded','used_usd',spent,'limit_usd',b.limit_usd);
  END IF;
  INSERT INTO public.api_usage(agent_id,provider,model,cost_usd,cost_is_estimate,budget_state)
    VALUES (p_agent_id,p_provider,p_model,amount,true,'reserved') RETURNING id INTO reservation;
  RETURN jsonb_build_object('allowed',true,'reservation_id',reservation,'reserved_usd',amount,
    'used_or_reserved_usd',spent+amount,'limit_usd',b.limit_usd,'warning',spent+amount >= b.limit_usd*b.warning_fraction);
END $$;

CREATE OR REPLACE FUNCTION public.settle_agent_budget(p_reservation_id uuid,p_actual_cost_usd numeric,p_input_tokens bigint,p_output_tokens bigint,p_tool_calls integer)
RETURNS jsonb LANGUAGE plpgsql SECURITY INVOKER SET search_path = pg_catalog, public AS $$
DECLARE
  a text;
  old_amount numeric;
  amount numeric;
BEGIN
  IF p_actual_cost_usd IS NULL OR p_actual_cost_usd < 0 OR p_actual_cost_usd > 1000000 OR p_input_tokens IS NULL OR p_output_tokens IS NULL OR p_tool_calls IS NULL OR least(p_input_tokens,p_output_tokens,p_tool_calls) < 0 THEN
    RAISE EXCEPTION 'invalid settlement';
  END IF;
  amount := ceil(p_actual_cost_usd * 100000000) / 100000000;
  SELECT agent_id INTO a FROM public.api_usage WHERE id = p_reservation_id;
  IF NOT FOUND THEN RAISE EXCEPTION 'reservation not found'; END IF;
  PERFORM 1 FROM public.agent_budgets WHERE agent_id = a FOR UPDATE;
  IF NOT FOUND THEN RAISE EXCEPTION 'budget not found'; END IF;
  SELECT cost_usd INTO old_amount FROM public.api_usage WHERE id = p_reservation_id AND budget_state = 'reserved' FOR UPDATE;
  IF NOT FOUND THEN RAISE EXCEPTION 'reservation already settled or missing'; END IF;
  UPDATE public.api_usage SET cost_usd=amount,cost_is_estimate=true,budget_state='settled',input_tokens=p_input_tokens,output_tokens=p_output_tokens,tool_calls=p_tool_calls WHERE id=p_reservation_id;
  IF amount > old_amount THEN
    UPDATE public.agent_budgets SET approved=false WHERE agent_id=a;
  END IF;
  RETURN jsonb_build_object('settled',true,'cost_usd',amount,'exceeded_reservation',amount > old_amount);
END $$;

REVOKE ALL ON FUNCTION public.reserve_agent_budget(text,text,text,numeric) FROM PUBLIC, anon, authenticated;
REVOKE ALL ON FUNCTION public.settle_agent_budget(uuid,numeric,bigint,bigint,integer) FROM PUBLIC, anon, authenticated;
GRANT EXECUTE ON FUNCTION public.reserve_agent_budget(text,text,text,numeric) TO service_role;
GRANT EXECUTE ON FUNCTION public.settle_agent_budget(uuid,numeric,bigint,bigint,integer) TO service_role;
COMMIT;
SELECT proname AS function_name FROM pg_proc JOIN pg_namespace n ON n.oid=pronamespace WHERE n.nspname='public' AND proname IN ('reserve_agent_budget','settle_agent_budget') ORDER BY proname;
