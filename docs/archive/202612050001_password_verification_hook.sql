-- Install on a Supabase Auth database, then select this function as the Password Verification hook.
create schema if not exists aspire_auth_private;

create table if not exists aspire_auth_private.sign_in_attempts (
  user_id uuid primary key references auth.users (id) on delete cascade,
  failed_at timestamptz[] not null default '{}',
  locked_until timestamptz
);

alter table aspire_auth_private.sign_in_attempts enable row level security;
revoke all on schema aspire_auth_private from public, anon, authenticated;
revoke all on table aspire_auth_private.sign_in_attempts from public, anon, authenticated;

create or replace function public.aspire_password_verification_attempt(event jsonb)
returns jsonb
language plpgsql
security definer
set search_path = ''
as $function$
declare
  account_id uuid := (event ->> 'user_id')::uuid;
  valid_password boolean := (event ->> 'valid')::boolean;
  checked_at timestamptz;
  recent_failures timestamptz[];
  pause_until timestamptz;
begin
  if account_id is null or valid_password is null then
    return jsonb_build_object('decision', 'continue');
  end if;

  insert into aspire_auth_private.sign_in_attempts (user_id)
    values (account_id)
    on conflict (user_id) do nothing;

  select failed_at, locked_until into recent_failures, pause_until
    from aspire_auth_private.sign_in_attempts
    where user_id = account_id
    for update;

  -- Use the time of the check after acquiring the row lock.
  checked_at := clock_timestamp();

  if pause_until > checked_at then
    return jsonb_build_object(
      'decision', 'reject',
      'message', 'The email or password is incorrect.',
      'should_logout_user', false
    );
  end if;

  if valid_password then
    recent_failures := '{}';
  else
    if pause_until is not null then
      recent_failures := '{}';
    end if;

    select coalesce(array_agg(attempt), '{}') into recent_failures
      from unnest(recent_failures) as failure(attempt)
      where attempt > checked_at - interval '10 minutes';

    recent_failures := array_append(recent_failures, checked_at);
  end if;

  update aspire_auth_private.sign_in_attempts
    set failed_at = recent_failures,
        locked_until = case when cardinality(recent_failures) >= 5
          then checked_at + interval '5 minutes'
          else null
        end
    where user_id = account_id;

  return jsonb_build_object('decision', 'continue');
end;
$function$;

revoke all on function public.aspire_password_verification_attempt(jsonb)
  from public, anon, authenticated;
grant usage on schema public to supabase_auth_admin;
grant execute on function public.aspire_password_verification_attempt(jsonb) to supabase_auth_admin;
