-- Keep replies separate from the immutable order snapshot and its archive.
alter table ofmenu.people add column welcomed_at timestamptz;
create table ofmenu.order_questions (
  order_id uuid primary key references ofmenu.customer_orders(id) on delete cascade,
  asked_at timestamptz not null default now(),
  answer text check (length(trim(answer)) between 1 and 400),
  answered_at timestamptz,
  answered_by uuid,
  check ((answer is null) = (answered_at is null) and (answer is null) = (answered_by is null))
);
alter table ofmenu.order_questions enable row level security;
revoke all on ofmenu.order_questions from public, anon, authenticated;

-- One small wake-up signal per recipient. Realtime never publishes order contents.
create table public.ofmenu_order_signals (
  recipient uuid primary key references auth.users(id) on delete cascade,
  changed_at timestamptz not null default clock_timestamp()
);
alter table public.ofmenu_order_signals enable row level security;
revoke all on public.ofmenu_order_signals from public, anon, authenticated;
grant select on public.ofmenu_order_signals to authenticated;
create policy own_signal on public.ofmenu_order_signals for select to authenticated
 using (recipient = (select auth.uid()));
do $$ begin
 if exists(select from pg_publication where pubname='supabase_realtime' and not puballtables) then
  alter publication supabase_realtime add table public.ofmenu_order_signals;
 end if;
end $$;

create or replace function ofmenu.daily_summary(restaurant uuid,d date) returns jsonb
 language sql stable set search_path=ofmenu,pg_catalog as $$
 with totals as (
  select b.id bid,b.ar,b.en,b.active,count(o.id) orders, count(distinct o.customer) customers,
   count(*) filter(where o.status='completed') completed,
   count(*) filter(where o.status='cancelled') cancelled,
   jsonb_agg(o.number order by o.number) filter(where o.status='completed') completed_numbers,
   jsonb_agg(o.number order by o.number) filter(where o.status='cancelled') cancelled_numbers,
   jsonb_agg(o.number order by o.number) filter(where o.status not in ('completed','cancelled')) open_numbers,
   coalesce(sum(o.subtotal) filter(where o.status='completed'),0) sales
  from branches b left join customer_orders o on o.rid=b.rid and o.bid=b.id
   and o.placed>=d::timestamp at time zone 'Africa/Cairo'
   and o.placed<(d+1)::timestamp at time zone 'Africa/Cairo'
  where b.rid=restaurant group by b.id
 )
 select coalesce(jsonb_agg(to_jsonb(t)||jsonb_build_object('cost',c.cost,'profit',t.sales-c.cost) order by t.ar),'[]')
 from totals t left join daily_costs c on c.bid=t.bid and c.day=d
$$;


-- Keep the first-login gate and the existing role checks on all legacy actions.
alter function ofmenu.dispatch_ready(text,jsonb) rename to dispatch_base;
revoke all on function ofmenu.dispatch_base(text,jsonb) from public,anon,authenticated;

create function ofmenu.dispatch_ready(op text,p jsonb) returns jsonb
language plpgsql security definer set search_path='' as $$
declare
  uid uuid:=auth.uid(); u ofmenu.people; o ofmenu.customer_orders;
  result jsonb; target uuid:=(p->>'id')::uuid; reason text;
  today date:=(now() at time zone 'Africa/Cairo')::date;
begin
  if op in ('welcome','ask_delay','reply_delay') then
    select * into strict u from ofmenu.people where id=uid and active and setup_complete for update;
    if op='welcome' and u.role='customer' then
      update ofmenu.people set welcomed_at=coalesce(welcomed_at,now()) where id=uid;
      return '{}'::jsonb;
    elsif op='ask_delay' and u.role='customer' then
      select * into o from ofmenu.customer_orders
        where id=target and customer=uid and status in ('accepted','preparing','ready')
          and eta<=now() for update;
      if not found then raise exception 'denied'; end if;
      insert into ofmenu.order_questions(order_id) values(o.id) on conflict do nothing;
      if not found then return jsonb_build_object('id',target); end if;
    elsif op='reply_delay' and u.role in ('branch','employee') then
      reason:=regexp_replace(p->>'answer','^[[:space:]]+|[[:space:]]+$','','g');
      if reason is null or length(reason) not between 1 and 400 then raise exception 'invalid reason'; end if;
      select x.* into o from ofmenu.customer_orders x
        join ofmenu.branches b on b.id=x.bid and b.active
        join ofmenu.restaurants r on r.id=x.rid and r.active and r.archived is null
        where x.id=target and x.bid=u.bid and x.rid=u.rid for update of x;
      if not found then raise exception 'denied'; end if;
      update ofmenu.order_questions set answer=reason,answered_by=uid,answered_at=now()
        where order_id=o.id and answered_at is null;
      if not found then raise exception 'denied'; end if;
    else raise exception 'denied';
    end if;
    insert into ofmenu.audit_logs(actor,action,target) values(uid,op,o.id);
    result:=jsonb_build_object('id',o.id);
  else
    if op='reserve' and target is not null and not exists(
      select from ofmenu.restaurant_tables where id=target and kind='table'
    ) then raise exception 'denied'; end if;
    if op='checkout' and not exists(
      select from ofmenu.restaurant_tables where id=(p->>'seat')::uuid and kind='table'
    ) then raise exception 'denied'; end if;
    if op='checkout' and p->>'bid' is not null and not exists (
      select from ofmenu.restaurant_tables where id=(p->>'seat')::uuid and bid=(p->>'bid')::uuid
        and holder=uid
    ) and not exists (select from ofmenu.customer_orders where id=target and customer=uid)
    then raise exception 'denied'; end if;
    result:=ofmenu.dispatch_base(op,p);
    if op in ('checkout','advance') then
      select * into strict o from ofmenu.customer_orders where id=target;
    end if;
  end if;

  if op in ('checkout','advance','ask_delay','reply_delay') then
    insert into public.ofmenu_order_signals(recipient)
      select v.id from ofmenu.people v where v.active and v.id<>uid and
        (v.id=o.customer or (v.role in ('branch','employee') and v.bid=o.bid)
          or (op in ('checkout','advance') and v.role='owner' and v.rid=o.rid))
      order by v.id
      on conflict(recipient) do update set changed_at=clock_timestamp();
  end if;
  if op<>'load' then return result; end if;
  select * into strict u from ofmenu.people where id=uid and active;
  if u.role='customer' then
    result:=result||jsonb_build_object('seats',(
      select jsonb_agg(entry order by n) from jsonb_array_elements(nullif(result->'seats','null'))
        with ordinality a(entry,n) where entry->>'kind'='table'));
    if not exists(
      select from ofmenu.restaurant_tables t join ofmenu.branches b on b.id=t.bid
      join ofmenu.restaurants r on r.id=b.rid
      where t.holder=uid and t.active and t.kind='table' and t.expires>now()
        and b.id=(p->>'bid')::uuid and r.id=(p->>'rid')::uuid
        and b.active and r.active and r.archived is null
    ) then
      result:=result-'items'-'categories'-'hidden';
    end if;
  end if;
  if u.role='admin' then
    return jsonb_set(result,'{restaurants}',coalesce((
      select jsonb_agg(entry||jsonb_build_object('locations',(
        select coalesce(jsonb_agg(jsonb_build_object(
          'ar',b.ar,'en',b.en,'customers',(select count(distinct x.customer)
            from ofmenu.customer_orders x where x.bid=b.id)) order by b.ar,b.id),'[]'::jsonb)
        from ofmenu.branches b where b.rid=(entry->>'id')::uuid
      )) order by n)
      from jsonb_array_elements(nullif(result->'restaurants','null')) with ordinality a(entry,n)
    ),'[]'::jsonb));
  end if;
  if u.role in ('branch','employee') then
    result:=result||jsonb_build_object('branch_day',(
      select jsonb_build_object('day',today,'orders',count(*),
       'customers',count(distinct x.customer),
       'completed',count(*) filter(where x.status='completed'),
       'cancelled',count(*) filter(where x.status='cancelled'))
      from ofmenu.customer_orders x where x.bid=u.bid
       and x.placed>=today::timestamp at time zone 'Africa/Cairo'
       and x.placed<(today+1)::timestamp at time zone 'Africa/Cairo'
    ));
  end if;
  if u.role in ('customer','branch','employee') then
    result:=result||jsonb_build_object('server_time',clock_timestamp(),
      'orders',(select jsonb_agg(entry||case when q.order_id is null then '{}'::jsonb
        else jsonb_build_object('asked_at',q.asked_at,'answer',q.answer,'answered_at',q.answered_at) end order by n)
        from jsonb_array_elements(nullif(result->'orders','null')) with ordinality a(entry,n)
        left join ofmenu.order_questions q on q.order_id=(entry->>'id')::uuid));
  end if;
  return result;
end $$;
revoke all on function ofmenu.dispatch_ready(text,jsonb) from public,anon,authenticated;
