-- Category type drives editor suggestions. Preserve the previous archive column order.
alter table ofmenu.restaurant_categories add column kind text not null default 'food' check(kind in ('food','drink'));
alter table ofmenu.restaurant_categories_history add column kind text;
update ofmenu.restaurant_categories set kind='drink'
 where ar ~ '(مشروب|عصير|عصائر|قهوة|شاي|كوكتيل)' or en ~* '(^|[^a-z])(drinks?|beverages?|juices?|coffee|tea|smoothies?)([^a-z]|$)';

create or replace function ofmenu.archive_restaurant() returns trigger language plpgsql set search_path=ofmenu,pg_catalog as $$
begin
 insert into restaurants_history select row_.*,now(),auth.uid() from restaurants row_ where id=new.id;
 insert into users_history select row_.*,now(),auth.uid() from users row_ where restaurant_id=new.id;
 insert into user_branches_history select row_.*,now(),auth.uid() from user_branches row_ where restaurant_id=new.id;
 insert into branches_history select row_.*,now(),auth.uid() from branches row_ where rid=new.id;
 insert into restaurant_categories_history(id,rid,ar,en,pos,active,kind,deleted_at,deleted_by) select row_.*,now(),auth.uid() from restaurant_categories row_ where rid=new.id;
 insert into restaurant_items_history select row_.*,now(),auth.uid() from restaurant_items row_ where rid=new.id;
 insert into restaurant_info_history select row_.*,now(),auth.uid() from restaurant_info row_ where restaurant_id=new.id;
 insert into restaurant_vats_history select row_.*,now(),auth.uid() from restaurant_vats row_ where restaurant_id=new.id;
 insert into branch_category_availability_history select row_.*,now(),auth.uid() from branch_category_availability row_ where branch_id in (select id from branches where rid=new.id);
 insert into branch_item_availability_history select row_.*,now(),auth.uid() from branch_item_availability row_ where branch_id in (select id from branches where rid=new.id);
 insert into restaurant_tables_history select row_.*,now(),auth.uid() from restaurant_tables row_ where bid in (select id from branches where rid=new.id);
 insert into customer_orders_history select row_.*,now(),auth.uid() from customer_orders row_ where rid=new.id;
 insert into customer_order_items_history select row_.*,now(),auth.uid() from customer_order_items row_ where order_id in (select id from customer_orders where rid=new.id);
 insert into restaurant_sizes_history select row_.*,now(),auth.uid() from restaurant_sizes row_ where restaurant_id=new.id;
 insert into item_sizes_history select row_.*,now(),auth.uid() from item_sizes row_ where item_id in (select id from restaurant_items where rid=new.id);
 insert into restaurant_add_ons_history select row_.*,now(),auth.uid() from restaurant_add_ons row_ where restaurant_id=new.id;
 insert into item_add_ons_history select row_.*,now(),auth.uid() from item_add_ons row_ where item_id in (select id from restaurant_items where rid=new.id);
 insert into customer_order_item_add_ons_history select row_.*,now(),auth.uid() from customer_order_item_add_ons row_ where order_item_id in (select i.id from customer_order_items i join customer_orders o on i.order_id=o.id where o.rid=new.id);
 return new;
end $$;

create or replace function ofmenu.daily_summary(restaurant uuid,d date) returns jsonb
 language sql stable set search_path=ofmenu,pg_catalog as $$
 with totals as (
  select b.id bid,b.ar,b.en,b.active,count(o.id) orders, count(distinct o.customer) customers,
   count(*) filter(where o.status='completed') completed,
   count(*) filter(where o.status='pending') waiting,
   count(*) filter(where o.status in ('accepted','preparing','ready')) in_progress,
   jsonb_agg(o.number order by o.number) filter(where o.status='pending') waiting_numbers,
   jsonb_agg(o.number order by o.number) filter(where o.status in ('accepted','preparing','ready')) progress_numbers,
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

create function ofmenu.check_menu_text(p jsonb) returns void language plpgsql
 set search_path='' as $$
declare info jsonb:=coalesce(p->'info',p);
begin
 if coalesce(p->>'ar','') collate "C" !~ '[ء-غف-يٱ]' or
    (p->>'ar') collate "C" ~ '[^ء-غف-يً-ْٰٱ ]' or
    (p->>'en') collate "C" ~ '[^a-zA-Z ]' or
    (p->>'description') collate "C" ~ '[^ء-غف-يً-ْٰٱ ]' or
    (p->>'description_en') collate "C" ~ '[^a-zA-Z ]' or
    (info->>'description') collate "C" ~ '[^ء-غف-يً-ْٰٱ ]' or
    (info->>'description_en') collate "C" ~ '[^a-zA-Z ]' or
    coalesce(info->>'phone','') !~ '^([0-9]{7,15})?$' or
    coalesce(info->>'whatsapp','') !~ '^([0-9]{7,15})?$' or
    (p->>'pos') !~ '^[0-9]{1,5}$' or
    (p->>'price') !~ '^[0-9]{1,8}([.][0-9]{1,2})?$' or
    (p->>'vat') !~ '^[0-9]{1,3}([.][0-9]{1,2})?$' or
    (p->>'code') collate "C" ~ '[^ء-غف-يa-zA-Z0-9 ]' then
   raise exception 'invalid menu text';
 end if;
end $$;
revoke all on function ofmenu.check_menu_text(jsonb) from public,anon,authenticated;

create or replace function ofmenu.dispatch_ready(op text,p jsonb) returns jsonb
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
    -- Let the existing role and ownership checks run first. A rejected write rolls back atomically.
    result:=ofmenu.dispatch_base(op,p);
    if op in ('restaurant','branch','category','item') then
      perform ofmenu.check_menu_text(p);
      if op='category' and p ? 'kind' then
        update ofmenu.restaurant_categories set kind=p->>'kind'
          where id=(result->>'id')::uuid and rid=(p->>'rid')::uuid;
      elsif op='item' then
        perform ofmenu.check_menu_text(value) from jsonb_array_elements((p->'sizes')||(p->'extras'));
      end if;
    elsif op='profile' and (coalesce(trim(p->>'name'),'')='' or
      ((p->>'name') collate "C" !~ '^[ء-غف-يً-ْٰٱ ]+$' and (p->>'name') collate "C" !~ '^[a-zA-Z ]+$')
      or coalesce(p->>'phone','') !~ '^([0-9]{7,15})?$') then
      raise exception 'invalid profile';
    end if;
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
