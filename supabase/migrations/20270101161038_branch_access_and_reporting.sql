-- Existing branch accounts remain branch leads. Employees only work their queue.
alter table ofmenu.people drop constraint people_check;
alter table ofmenu.people add constraint people_scope check (
 (role in ('admin','customer') and rid is null and bid is null) or
 (role='owner' and rid is not null and bid is null) or
 (role in ('branch','employee') and rid is not null and bid is not null));
alter table ofmenu.invitations drop constraint invitations_role_check;
alter table ofmenu.invitations add column bid uuid,
 add foreign key(rid,bid) references ofmenu.branches(rid,id),
 add constraint invitation_scope check (
 (role='admin' and rid is null and bid is null) or
 (role='owner' and rid is not null and bid is null) or
 (role in ('branch','employee') and rid is not null and bid is not null));
alter table ofmenu.invitations add column invitation_id uuid default gen_random_uuid() not null unique;
create index order_customers on ofmenu.customer_orders(rid,customer);
create index branch_queue on ofmenu.customer_orders(bid,placed desc);

create table ofmenu.attendance(
 id bigint generated always as identity primary key,
 employee uuid not null, employee_name text not null,
 rid uuid not null,bid uuid not null,session_id uuid not null,
 started timestamptz not null default now(), last_seen timestamptz not null default now(),
 ended timestamptz, reason text check(reason in ('logout','disconnected','reassigned')),
 foreign key(rid,bid) references ofmenu.branches(rid,id),
 check(ended is null or ended>=started)
);
create unique index open_visit on ofmenu.attendance(session_id) where ended is null;
create index visits_by_employee on ofmenu.attendance(employee) where ended is null;
create index visits_by_restaurant on ofmenu.attendance(rid,started);
alter table ofmenu.attendance enable row level security;
revoke all on ofmenu.attendance from public,anon,authenticated;

create function ofmenu.close_visits() returns trigger language plpgsql set search_path='' as $$
begin
 if (old.rid,old.bid,old.active,old.role) is distinct from (new.rid,new.bid,new.active,new.role) then
  update ofmenu.attendance set ended=case when last_seen<now()-interval '2 minutes' then last_seen else now() end,
   reason=case when last_seen<now()-interval '2 minutes' then 'disconnected' else 'reassigned' end
   where employee=old.id and ended is null;
 end if;
 return new;
end $$;
create trigger close_on_transfer after update of rid,bid,active,role on ofmenu.people
 for each row execute function ofmenu.close_visits();

-- The authenticated JWT session is the attendance key. Only server time is used.
create function ofmenu.record_visit(u ofmenu.people, leaving boolean) returns void
 language plpgsql set search_path=ofmenu,pg_catalog as $$
declare sid uuid:=(auth.jwt()->>'session_id')::uuid;
begin
 if sid is null or not exists(select 1 from auth.sessions where id=sid and user_id=u.id) then
  raise exception 'invalid session';
 end if;
 update attendance set ended=last_seen,reason='disconnected'
 where employee=u.id and ended is null and last_seen<now()-interval '2 minutes';
 if leaving then
  update attendance set ended=now(),last_seen=now(),reason='logout'
    where session_id=sid and employee=u.id and ended is null;
 else
  insert into attendance(employee,employee_name,rid,bid,session_id)
  values(u.id,u.name,u.rid,u.bid,sid)
  on conflict(session_id) where ended is null do update set last_seen=now();
 end if;
end $$;

-- Split at local midnight and merge overlapping devices before summing time.
create function ofmenu.workday(restaurant uuid,lo timestamptz,hi timestamptz)
returns jsonb language sql stable set search_path=ofmenu,pg_catalog as $$
 with visits as (
  select employee,employee_name,bid,started,
   coalesce(ended,case when last_seen<now()-interval '2 minutes' then last_seen end) stopped,
   coalesce(reason,case when last_seen<now()-interval '2 minutes' then 'disconnected' else 'online' end) state
  from attendance where rid=restaurant and started<hi and coalesce(ended,last_seen+interval '2 minutes')>=lo
 ), spans as (
  select *,tstzrange(greatest(lo,started),least(hi,coalesce(stopped,now())),'[)') span
  from visits where coalesce(stopped,now())>=lo
 ), grouped as (
  select employee,(array_agg(employee_name order by started desc))[1] employee_name,
   range_agg(span) merged,
   jsonb_agg(jsonb_build_object('bid',bid,'state',state,
    'start',to_char(started at time zone 'Africa/Cairo','YYYY-MM-DD HH24:MI'),
    'end',to_char(stopped at time zone 'Africa/Cairo','YYYY-MM-DD HH24:MI')) order by started) sessions
  from spans group by employee
 )
 select coalesce(jsonb_agg(jsonb_build_object('id',employee,'name',employee_name,'sessions',sessions,
  'seconds',coalesce((select floor(sum(extract(epoch from upper(t)-lower(t)))) from unnest(merged) t),0))
  order by employee_name),'[]') from grouped
$$;

create table ofmenu.daily_costs(
 rid uuid not null, bid uuid not null, day date not null,
 cost numeric(14,2) not null check(cost>=0 and cost<'Infinity'::numeric),
 recorded_by uuid not null, recorded_at timestamptz not null default now(),
 primary key (bid,day),foreign key(rid,bid) references ofmenu.branches(rid,id)
);
alter table ofmenu.daily_costs enable row level security;
revoke all on ofmenu.daily_costs from public,anon,authenticated;

-- All orders placed within the selected Cairo calendar day, including inactive branches.
create function ofmenu.daily_summary(restaurant uuid,d date) returns jsonb
 language sql stable set search_path=ofmenu,pg_catalog as $$
 with totals as (
  select b.id bid,b.ar,b.en,b.active,count(o.id) orders,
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

-- Account creation is a reservation until the owner verifies their email.
create function ofmenu.manage_team(u ofmenu.people, op text, p jsonb)
returns uuid language plpgsql set search_path=ofmenu,pg_catalog as $$
declare
 mail text:=lower(trim(p->>'email')); handle text:=nullif(lower(trim(p->>'username')),'');
 destination uuid:=(p->>'rid')::uuid; branch_id uuid:=(p->>'bid')::uuid;
 desired text:=p->>'role'; target uuid:=(p->>'id')::uuid; v people;
begin
 if op='revoke_invitation' then
  delete from invitations i where i.invitation_id=target and (
    (u.role='admin' and i.role='owner') or
    (u.role='owner' and i.rid=u.rid and i.role in ('branch','employee')) or
    (u.role='branch' and i.bid=u.bid and i.role='employee'));
  if not found then raise exception 'denied'; end if;
  return target;
 end if;
 if op='assign' then
  if mail is null or mail !~ '^[^[:space:]@]+@[^[:space:]@]+[.][^[:space:]@]+$'
   or length(mail)>254 or (handle is not null and handle !~ '^[a-z0-9_ ]{3,32}$')
   or desired is null or destination is null then raise exception 'invalid account'; end if;
  if not coalesce(
    (u.role='admin' and desired='owner' and branch_id is null) or
    (u.role='owner' and desired in ('branch','employee') and u.rid=destination and branch_id is not null) or
    (u.role='branch' and desired='employee' and u.rid=destination and u.bid=branch_id),false)
    then raise exception 'denied'; end if;
  if not exists(select from restaurants where id=destination and archived is null)
    or exists(select from invitations where email=mail) then raise exception 'not available'; end if;
  select v1.* into v from people v1 join auth.users au on au.id=v1.id
   where lower(au.email)=mail and au.email_confirmed_at is not null for update of v1;
  if not found then
   if exists(select from people where username=handle) then raise exception 'not available'; end if;
   insert into invitations(email,username,role,rid,bid) values(mail,handle,desired,destination,branch_id)
    returning invitation_id into target;
   return target;
  end if;
 else
  select * into strict v from people where id=target for update;
 end if;
 if v.id=u.id or not coalesce(
   (v.role='customer' and op='assign' and v.active) or
   (u.role='admin' and v.role='owner' and (op<>'assign' or v.rid=destination)) or
   (u.role='owner' and v.rid=u.rid and v.role in ('branch','employee')) or
   (u.role='branch' and v.bid=u.bid and v.role='employee'),false)
   then raise exception 'denied'; end if;
 if op='user_state' then
  update people set active=not active where id=v.id;
 elsif op='assign' then
  if exists(select from customer_orders where customer=v.id and status not in ('completed','cancelled')) then raise exception 'active order'; end if;
  update people set role=desired,rid=destination,bid=branch_id where id=v.id;
 else raise exception 'denied';
 end if;
 return v.id;
end $$;

create or replace function ofmenu.dispatch_ready(op text,p jsonb) returns jsonb language plpgsql security definer set search_path=ofmenu,pg_catalog as $$
declare
 u people; uid uuid:=auth.uid(); a boolean; m boolean; staff boolean;
 rid_ uuid:=(p->>'rid')::uuid; bid_ uuid:=(p->>'bid')::uuid; k uuid:=(p->>'id')::uuid;
 work_date date:=coalesce((p->>'day')::date,(now() at time zone 'Africa/Cairo')::date);
 lo timestamptz:=work_date::timestamp at time zone 'Africa/Cairo';
 hi timestamptz:=(work_date+1)::timestamp at time zone 'Africa/Cairo';
 next_ text:=p->>'status'; o customer_orders; s restaurant_tables; x jsonb; res jsonb;
begin
 -- Only verified primary email ownership can redeem an invitation.
 if exists(select from invitations) then
  with invite as (
   delete from invitations i using auth.users au where au.id=uid and lower(au.email)=i.email and au.email_confirmed_at is not null
   and exists(select from people where id=uid and role='customer')
   and not exists(select from customer_orders where customer=uid and status not in ('completed','cancelled'))
   returning i.*
  ) update people v set role=i.role,rid=i.rid,bid=i.bid,username=coalesce(i.username,v.username) from invite i where v.id=uid;
 end if;
 select * into strict u from people where id=uid and active for update;

 a:=u.role='admin'; m:=u.role='owner'; staff:=u.role<>'customer';
 if u.rid is not null and not exists(select from restaurants where id=u.rid and active and archived is null) then raise exception 'disabled'; end if;
 if u.bid is not null and not exists(select from branches where id=u.bid and active) then raise exception 'disabled'; end if;

 if u.role in ('branch','employee') and op in ('load','sign_out') then
  perform record_visit(u,op='sign_out');
 end if;
 if op='sign_out' then return '{}';
 elsif op='load' then
  if a then
   return jsonb_build_object('me',to_jsonb(u),
    'restaurants',(select jsonb_agg(jsonb_build_object(
     'id',r.id,'ar',r.ar,'en',r.en,'active',r.active,
     'customers',(select count(distinct customer) from customer_orders where rid=r.id),
     'managers',(select jsonb_agg(jsonb_build_object('id',v.id,'username',v.username,'active',v.active))
        from people v where v.role='owner' and v.rid=r.id),
     'pending',(select jsonb_agg(jsonb_build_object('id',i.invitation_id,'username',i.username))
        from invitations i where i.rid=r.id and i.role='owner')) order by r.ar)
      from restaurants r where r.archived is null));
  end if;
  res:=jsonb_build_object('me',to_jsonb(u));
  if u.role in ('branch','employee') then
   res:=res||jsonb_build_object(
    'restaurants',(select jsonb_agg(jsonb_build_object('id',id,'ar',ar,'en',en)) from restaurants where id=u.rid),
    'branches',(select jsonb_agg(jsonb_build_object('id',id,'rid',rid,'ar',ar,'en',en)) from branches where id=u.bid),
    'orders',(select jsonb_agg(to_jsonb(z)-'customer' order by placed desc) from (
      (select * from customer_orders where bid=u.bid and status not in ('completed','cancelled'))
      union all
      (select * from customer_orders where bid=u.bid and status in ('completed','cancelled') order by placed desc limit 200)
    ) z));
   if u.role='employee' then return res; end if;
  else
   res:=res||jsonb_build_object(
    'restaurants',(select jsonb_agg(r order by ar) from restaurants r where r.id=u.rid or (not staff and active and archived is null)),
    'branches',(select jsonb_agg(b order by ar) from branches b where (m and b.rid=u.rid) or
     (not staff and active and exists(select from restaurants r where r.id=b.rid and r.active and r.archived is null))));
  end if;
  if m then
   res:=res||jsonb_build_object('day',work_date,'today',(now() at time zone 'Africa/Cairo')::date,
    'attendance',workday(u.rid,lo,hi),'summary',daily_summary(u.rid,work_date));
  elsif not staff then
   res:=res||jsonb_build_object('orders',(select jsonb_agg(z order by placed desc)
    from (select * from customer_orders where customer=uid order by placed desc limit 200) z));
  end if;
  if staff then
   res:=res||jsonb_build_object(
    'people',(select jsonb_agg(jsonb_build_object('id',v.id,'name',v.name,'username',v.username,'active',v.active,
       'rid',v.rid,'bid',v.bid,'role',v.role,'email',au.email) order by v.name)
      from people v join auth.users au on au.id=v.id where v.rid=u.rid and v.role in ('branch','employee') and (m or v.bid=u.bid)),
    'pending',(select jsonb_agg(jsonb_build_object('id',i.invitation_id,'username',i.username,'bid',i.bid,'role',i.role))
      from invitations i where i.rid=u.rid and i.role in ('branch','employee') and (m or (i.bid=u.bid and i.role='employee'))));
  end if;
  return res||jsonb_build_object(
   'categories',(select jsonb_agg(c order by pos,ar) from restaurant_categories c where c.rid=u.rid or (not staff and c.active and c.rid=rid_ and exists(select from restaurants r where r.id=c.rid and r.active and r.archived is null))),
   'items',(select jsonb_agg(i order by pos,ar) from restaurant_items i where i.rid=u.rid or
    (not staff and i.visible and i.active and i.rid=rid_ and exists(select from restaurants r where r.id=i.rid and r.active and r.archived is null)
     and exists(select from restaurant_categories c where c.id=i.cid and c.active))),
   'hidden',(select jsonb_agg(h) from hidden h join branches b on h.bid=b.id where (m and b.rid=u.rid) or b.id=u.bid or (not staff and h.bid=bid_ and b.active)),
   'seats',(select jsonb_agg((to_jsonb(t)-'holder')||jsonb_build_object('mine',coalesce(holder=uid and expires>now(),false),'busy',coalesce(expires>now(),false)) order by kind desc,number)
    from restaurant_tables t where t.bid=u.bid or (not staff and t.bid=bid_ and active and exists(select from branches b join restaurants r on b.rid=r.id where b.id=t.bid and b.active and r.active and r.archived is null))));

 elsif op='preferences' then
  update people set lang=p->>'lang',dark=(p->>'dark')::boolean where id=uid;
  return '{}';
 elsif op='profile' then
  update people set name=left(p->>'name',100),phone=left(p->>'phone',32) where id=uid;
 elsif op='reserve' and not staff then
  if exists(select from customer_orders where customer=uid and status not in ('completed','cancelled')) then raise exception 'active order'; end if;
  update restaurant_tables set holder=null,expires=null where holder=uid;
  if k is not null then
   update restaurant_tables t set holder=uid,expires=now()+interval '15 minutes' where t.id=k and active and (expires is null or expires<=now())
    and exists(select from branches b join restaurants r on r.id=b.rid where b.id=t.bid and b.active and r.active and r.archived is null);
   if not found then raise exception 'busy'; end if;
  end if;
 elsif op='checkout' and not staff then
  k:=checkout(uid,p);
 elsif op='advance' then
  select * into o from customer_orders where id=k and
   ((u.role in ('branch','employee') and bid=u.bid) or
    (u.role='customer' and customer=uid and status='pending' and next_='cancelled')) for update;
  if not found then raise exception 'denied'; end if;
  if o.status in ('completed','cancelled') or next_ is null or (next_<>'cancelled' and next_<>case o.status when 'pending' then 'accepted' when 'accepted' then 'preparing' when 'preparing' then 'ready' else 'completed' end) then raise exception 'invalid transition'; end if;
  update customer_orders set status=next_,eta=case when next_='accepted' then now()+make_interval(mins=>greatest(1,least(240,coalesce((p->>'minutes')::int,15)))) else eta end,
  timeline=timeline||jsonb_build_object('status',next_,'at',now()) where id=k;
  if next_ in ('completed','cancelled') then update restaurant_tables set holder=null,expires=null where id=o.seat; end if;

 elsif op in ('assign','user_state','revoke_invitation') and u.role in ('admin','owner','branch') then
  k:=manage_team(u,op,p);
 elsif op='restaurant' and a then
  if k is null then
   insert into restaurants(ar,en) values(trim(p->>'ar'),coalesce(p->>'en','')) returning id into k;
  else
   update restaurants set ar=trim(p->>'ar'),en=coalesce(p->>'en','') where id=k and archived is null;
   if not found then raise exception 'denied'; end if;
  end if;
 elsif op='restaurant' and m and k=u.rid then
  update restaurants set ar=p->>'ar',en=p->>'en',info=p->'info',vat=(p->>'vat')::numeric where id=u.rid;

 elsif op='daily_cost' and m then
  if work_date>(now() at time zone 'Africa/Cairo')::date or
    not exists(select from branches where id=bid_ and rid=u.rid) then raise exception 'denied'; end if;
  insert into daily_costs(rid,bid,day,cost,recorded_by)
   values(u.rid,bid_,work_date,(p->>'cost')::numeric,uid)
   on conflict(bid,day) do update set cost=excluded.cost,recorded_by=uid,recorded_at=now();

 elsif op='toggle' and (a or m) then
  if a and p->>'type' is distinct from 'restaurants' then raise exception 'denied'; end if;
  case p->>'type'
   when 'restaurants' then
    if not a then raise exception 'denied'; end if;
    perform from restaurants where id=k and archived is null for update;
    if not found then raise exception 'denied'; end if;
    if exists(select from customer_orders where rid=k and status not in ('completed','cancelled')) then raise exception 'active order'; end if;
    update restaurants set active=not active where id=k;
   when 'branches' then
    perform from branches where id=k and rid=u.rid for update;
    if not found then raise exception 'denied'; end if;
    if exists(select from customer_orders where bid=k and status not in ('completed','cancelled')) then raise exception 'active order'; end if;
    update branches set active=not active where id=k and rid=u.rid;
   when 'categories' then update restaurant_categories set active=not active where id=k and rid=u.rid;
   when 'items' then update restaurant_items set active=not active where id=k and rid=u.rid;
   else raise exception 'invalid type';
  end case;
  if not found then raise exception 'denied'; end if;
 elsif op='branch' and m and rid_=u.rid then
  if k is null then
   insert into branches(rid,ar,en,code,info) values(rid_,p->>'ar',p->>'en',p->>'code',p->'info') returning id into k;
  else
   update branches set ar=p->>'ar',en=p->>'en',code=p->>'code',info=p->'info' where rid=rid_ and id=k;
   if not found then raise exception 'denied'; end if;
  end if;
 elsif op='category' and m and rid_=u.rid then
  if k is null then
   insert into restaurant_categories(rid,ar,en,pos) values(rid_,p->>'ar',p->>'en',(p->>'pos')::int) returning id into k;
  else
   update restaurant_categories set ar=p->>'ar',en=p->>'en',pos=(p->>'pos')::int where rid=rid_ and id=k;
   if not found then raise exception 'denied'; end if;
  end if;
 elsif op='item' and m and rid_=u.rid then
  if jsonb_typeof(p->'sizes')<>'array' or jsonb_typeof(p->'extras')<>'array' then raise exception 'invalid options'; end if;
  for x in select value from jsonb_array_elements((p->'sizes')||(p->'extras')) loop
   if coalesce(trim(x->>'ar'),'')='' or coalesce(x->>'price','') !~ '^[0-9]{1,8}(\.[0-9]{1,2})?$' or jsonb_typeof(x->'price')<>'number' then raise exception 'invalid option'; end if;
  end loop;
  insert into restaurant_items(id,rid,cid,ar,en,description,description_en,image,price,pos,sizes,extras,minimum,maximum,notes,visible)
  values(coalesce(k,gen_random_uuid()),rid_,(p->>'cid')::uuid,p->>'ar',p->>'en',p->>'description',p->>'description_en',p->>'image',(p->>'price')::numeric,
    (p->>'pos')::int,p->'sizes',p->'extras',(p->>'minimum')::int,(p->>'maximum')::int,(p->>'notes')::boolean,(p->>'visible')::boolean)
  on conflict(id) do update set cid=excluded.cid,ar=excluded.ar,en=excluded.en,description=excluded.description,description_en=excluded.description_en,
   image=excluded.image,price=excluded.price,pos=excluded.pos,sizes=excluded.sizes,extras=excluded.extras,minimum=excluded.minimum,
   maximum=excluded.maximum,notes=excluded.notes,visible=excluded.visible where restaurant_items.rid=rid_ returning id into k;
  if not found then raise exception 'denied'; end if;
 elsif op in ('layout','availability') and u.role='branch' and bid_=u.bid then
  select rid into strict rid_ from branches where id=bid_ and id=u.bid for update;
  if op='layout' then
   if not coalesce((p->>'table')::int between 0 and 500 and (p->>'chair')::int between 0 and 500,false) then raise exception 'bad count'; end if;
   perform from restaurant_tables where bid=bid_ for update;
   if exists(select from restaurant_tables where bid=bid_ and number>(p->>kind)::int and expires>now()) then raise exception 'busy'; end if;
   update restaurant_tables set active=number<=(p->>kind)::int where bid=bid_;
   insert into restaurant_tables(bid,kind,number) select bid_,t,n from unnest(array['chair','table']) t cross join lateral generate_series(1,(p->>t)::int) n on conflict do nothing;
  else
   if not exists(select from restaurant_categories where rid=rid_ and id=k) and not exists(select from restaurant_items where rid=rid_ and id=k) then raise exception 'denied'; end if;
   if (p->>'available')::boolean then delete from hidden where bid=bid_ and target=k;
   else insert into hidden values(bid_,k) on conflict do nothing; end if;
  end if;
 else raise exception 'denied';
 end if;
 insert into audit_logs(actor,action,target) values(uid,op,coalesce(k,bid_));
 return jsonb_build_object('id',k);
end $$;
create or replace function ofmenu.can_upload(path text) returns boolean
language sql stable security definer set search_path='' as $$
 select exists(select from ofmenu.people v join ofmenu.restaurants r on r.id=v.rid
  where v.id=auth.uid() and v.active and v.setup_complete and v.role='owner'
    and r.active and r.archived is null and v.rid::text=split_part(path,'/',1))
$$;
revoke all on function ofmenu.close_visits(),ofmenu.record_visit(ofmenu.people,boolean),
 ofmenu.workday(uuid,timestamptz,timestamptz),ofmenu.daily_summary(uuid,date),
 ofmenu.manage_team(ofmenu.people,text,jsonb),ofmenu.dispatch_ready(text,jsonb)
 from public,anon,authenticated;
