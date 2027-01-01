-- The Data API exposes a single invoker RPC. Tables live outside public.
create schema ofmenu;
revoke all on schema ofmenu from public, anon, authenticated;
grant usage on schema ofmenu to authenticated;
set search_path = ofmenu, pg_catalog;
create table restaurants(
 id uuid primary key default gen_random_uuid(), ar text not null check(trim(ar)<>''), en text not null,
 vat numeric(5,2) not null default 0 check(vat between 0 and 100),
 info jsonb not null default '{}', active boolean not null default true, archived timestamptz);
create table branches(
 id uuid primary key default gen_random_uuid(), rid uuid not null references restaurants,
 ar text not null check(trim(ar)<>''), en text not null, code text not null,
 info jsonb not null default '{}', active boolean not null default true,
 unique(rid,id),unique(rid,code));
create table people(
 id uuid primary key references auth.users on delete cascade, name text not null, phone text not null default '',
 role text not null default 'customer', rid uuid references restaurants, bid uuid, active boolean not null default true,
 lang text check(lang in ('ar','en')), dark boolean,
 foreign key(rid,bid) references branches(rid,id),
 check((role in ('customer','admin') and rid is null and bid is null)
 or (role='owner' and rid is not null and bid is null)
 or (role='branch' and rid is not null and bid is not null)));
alter table people add column username text unique check(username ~ '^[a-z0-9_]{3,32}$');
create table invitations(email text primary key,username text unique,role text not null check(role in ('admin','owner')),rid uuid references restaurants);
create table login_limits(username text primary key,started timestamptz not null,attempts int not null);
create index on people(rid,bid);
create table restaurant_categories(
 id uuid primary key default gen_random_uuid(),rid uuid not null references restaurants,
 ar text not null check(trim(ar)<>''),en text not null, pos int not null default 0, active boolean not null default true,unique(rid,id));
create table restaurant_items(
 id uuid primary key default gen_random_uuid(),rid uuid not null, cid uuid not null,
 ar text not null check(trim(ar)<>''),en text not null,description text,description_en text,
 image text,price numeric(10,2) not null check(price>=0), pos int not null,
 sizes jsonb not null, extras jsonb not null, minimum int not null,maximum int not null,
 notes boolean not null, visible boolean not null,active boolean not null default true,
 foreign key(rid,cid) references restaurant_categories(rid,id), check(minimum between 0 and maximum and maximum<=jsonb_array_length(extras)));
create index on restaurant_items(rid,cid);
create table hidden(bid uuid references branches, target uuid, primary key(bid,target));
create table restaurant_tables(
 id uuid primary key default gen_random_uuid(),bid uuid not null references branches,
 kind text not null check(kind in ('table','chair')), number int not null check(number>0),
 active boolean not null default true, holder uuid, expires timestamptz, unique(bid,kind,number));
create index on restaurant_tables(holder);
create table customer_orders(
 id uuid primary key, number bigint generated always as identity, customer uuid not null,
 rid uuid not null, bid uuid not null, seat uuid not null references restaurant_tables, label text not null,
 lines jsonb not null, subtotal numeric(14,2) not null,vat numeric(5,2) not null,total numeric(14,2) not null,
 status text not null default 'pending', placed timestamptz not null default now(), eta timestamptz,
 timeline jsonb not null default jsonb_build_array(jsonb_build_object('status','pending','at',now())),
 foreign key (rid,bid) references branches(rid,id));
create unique index seat_in_use on customer_orders(seat) where status not in ('completed','cancelled');
create unique index active_customer on customer_orders(customer) where status not in ('completed','cancelled');
create index on customer_orders(rid,bid,placed desc);
create index on customer_orders(customer,placed desc);
create table audit_logs(id bigint generated always as identity primary key, actor uuid not null, action text not null, target uuid, at timestamptz not null default now());
-- Relational projections of the validated catalog and immutable order snapshots.
create table admin(id uuid primary key references people on delete cascade);
create table customers(id uuid primary key references people on delete cascade);
create table users(id uuid primary key references people on delete cascade,restaurant_id uuid not null references restaurants,unique(restaurant_id,id));
create table user_branches(user_id uuid primary key,restaurant_id uuid not null,branch_id uuid not null,
 foreign key(restaurant_id,user_id) references users(restaurant_id,id) on delete cascade,
 foreign key(restaurant_id,branch_id) references branches(rid,id));
create function project_role() returns trigger language plpgsql set search_path=ofmenu,pg_catalog as $$
begin
 delete from users where id=new.id;
 delete from admin where id=new.id;
 if new.role='admin' then insert into admin values(new.id);
 elsif new.role='customer' then insert into customers values(new.id) on conflict do nothing;
 else
 insert into users values(new.id,new.rid);
 if new.bid is not null then insert into user_branches values(new.id,new.rid,new.bid); end if;
 end if;
 return new;
end $$;
create trigger sync_role after insert or update of role,rid,bid on people for each row execute function project_role();
alter table customer_orders add foreign key(customer) references customers;
alter table restaurant_tables add foreign key(holder) references customers;

create table restaurant_info(id uuid primary key,restaurant_id uuid not null references restaurants,branch_id uuid references branches,details jsonb not null);
create table restaurant_vats(restaurant_id uuid primary key references restaurants,vat_percentage numeric(5,2) not null);
create function project_info() returns trigger language plpgsql set search_path=ofmenu,pg_catalog as $$
begin
 if tg_table_name='restaurants' then
 insert into restaurant_info values(new.id,new.id,null,new.info) on conflict(id) do update set details=new.info;
 insert into restaurant_vats values(new.id,new.vat) on conflict(restaurant_id) do update set vat_percentage=new.vat;
 else
 insert into restaurant_info values(new.id,new.rid,new.id,new.info) on conflict(id) do update set details=new.info;
 end if;
 return new;
end $$;
create trigger sync_info after insert or update on restaurants for each row execute function project_info();
create trigger sync_branch_info after insert or update on branches for each row execute function project_info();

create table branch_category_availability(branch_id uuid references branches,category_id uuid references restaurant_categories,is_available boolean,primary key(branch_id,category_id));
create table branch_item_availability(branch_id uuid references branches,item_id uuid references restaurant_items,is_available boolean,primary key(branch_id,item_id));
create function sync_availability() returns trigger language plpgsql set search_path=ofmenu,pg_catalog as $$
declare h hidden:=coalesce(new,old);
begin
 if exists(select from restaurant_categories where id=h.target) then
 insert into branch_category_availability values(h.bid,h.target,tg_op='DELETE') on conflict(branch_id,category_id) do update set is_available=excluded.is_available;
 else
 insert into branch_item_availability values(h.bid,h.target,tg_op='DELETE') on conflict(branch_id,item_id) do update set is_available=excluded.is_available;
 end if;
 return null;
end $$;
create trigger sync_hidden after insert or delete on hidden for each row execute function sync_availability();

create table restaurant_sizes(id uuid primary key default gen_random_uuid(),restaurant_id uuid references restaurants,name_ar text,name_en text);
create table restaurant_add_ons(like restaurant_sizes including all,price numeric(10,2),foreign key(restaurant_id) references restaurants);
create table item_sizes(item_id uuid references restaurant_items,size_id uuid references restaurant_sizes,price numeric(10,2),display_order int,primary key(item_id,size_id));
create table item_add_ons(item_id uuid references restaurant_items,add_on_id uuid references restaurant_add_ons,display_order int,primary key(item_id,add_on_id));
create function project_options() returns trigger language plpgsql set search_path=ofmenu,pg_catalog as $$
declare opt record; k uuid;
begin
 if tg_op='UPDATE' and new.sizes=old.sizes and new.extras=old.extras then return new; end if;
 delete from item_sizes where item_id=new.id;
 delete from item_add_ons where item_id=new.id;
 for opt in select * from jsonb_array_elements(new.sizes) with ordinality a(v,n) loop
 insert into restaurant_sizes(restaurant_id,name_ar,name_en) values(new.rid,opt.v->>'ar',opt.v->>'en') returning id into k;
 insert into item_sizes values(new.id,k,(opt.v->>'price')::numeric,opt.n);
 end loop;
 for opt in select * from jsonb_array_elements(new.extras) with ordinality a(v,n) loop
 insert into restaurant_add_ons(restaurant_id,name_ar,name_en,price) values(new.rid,opt.v->>'ar',opt.v->>'en',(opt.v->>'price')::numeric) returning id into k;
 insert into item_add_ons values(new.id,k,opt.n);
 end loop;
 return new;
end $$;
create trigger sync_options after insert or update on restaurant_items for each row execute function project_options();

create table customer_order_items(id uuid primary key default gen_random_uuid(),order_id uuid not null references customer_orders,item_id uuid not null references restaurant_items,
 size_id uuid references restaurant_sizes,item_name_snapshot text not null,item_price_snapshot numeric(12,2),quantity int,customer_note text);
create index on customer_order_items(order_id);
create table customer_order_item_add_ons(order_item_id uuid references customer_order_items,add_on_id uuid references restaurant_add_ons,
 name_snapshot text,price_snapshot numeric(10,2),primary key(order_item_id,add_on_id));
create table order_status_history(id bigint generated always as identity primary key,order_id uuid not null references customer_orders,
 old_status text,new_status text,changed_at timestamptz default now(),changed_by uuid);
create table customer_sessions(id uuid primary key default gen_random_uuid(),customer_id uuid references customers,restaurant_id uuid references restaurants,
 branch_id uuid references branches,resource_id uuid references restaurant_tables,active_order_id uuid references customer_orders,status text,started_at timestamptz default now(),completed_at timestamptz);
create function project_seat() returns trigger language plpgsql set search_path=ofmenu,pg_catalog as $$
begin
 if old.holder is not null then
 update customer_sessions set status='closed',completed_at=now() where resource_id=new.id and completed_at is null;
 end if;
 if new.holder is not null then
 insert into customer_sessions(customer_id,restaurant_id,branch_id,resource_id,status)
 select new.holder,rid,id,new.id,'reserved' from branches where id=new.bid;
 end if;
 return new;
end $$;
create trigger sync_seat after update of holder on restaurant_tables for each row execute function project_seat();
create function project_order() returns trigger language plpgsql set search_path=ofmenu,pg_catalog as $$
declare l jsonb; k uuid; i restaurant_items; opt record; pos int;
begin
 insert into order_status_history(order_id,old_status,new_status,changed_by) values(new.id,old.status,new.status,auth.uid());
 if tg_op='INSERT' then
 update customer_sessions set active_order_id=new.id,status='ordered' where resource_id=new.seat and completed_at is null;
 for l in select value from jsonb_array_elements(new.lines) loop
 select * into strict i from restaurant_items where id=(l->>'id')::uuid;
 insert into customer_order_items(order_id,item_id,size_id,item_name_snapshot,item_price_snapshot,quantity,customer_note)
 values(new.id,i.id,(select size_id from item_sizes where item_id=i.id and i.sizes->(display_order-1)=l->'size' limit 1),
 l->>'ar',(l->>'unit')::numeric,(l->>'qty')::int,l->>'note') returning id into k;
 pos:=0;
 for opt in select value v from jsonb_array_elements(l->'extras') loop
 select min(display_order) into strict pos from item_add_ons where item_id=i.id and display_order>pos and i.extras->(display_order-1)=opt.v;
 insert into customer_order_item_add_ons select k,add_on_id,opt.v->>'ar',(opt.v->>'price')::numeric from item_add_ons where item_id=i.id and display_order=pos;
 end loop;
 end loop;
 end if;
 return new;
end $$;
create trigger sync_order after insert or update of status on customer_orders for each row execute function project_order();

create table restaurants_history(like restaurants,deleted_at timestamptz not null,deleted_by uuid);
create table users_history(like users,deleted_at timestamptz not null,deleted_by uuid);
create table user_branches_history(like user_branches,deleted_at timestamptz not null,deleted_by uuid);
create table branches_history(like branches,deleted_at timestamptz not null,deleted_by uuid);
create table restaurant_categories_history(like restaurant_categories,deleted_at timestamptz not null,deleted_by uuid);
create table restaurant_items_history(like restaurant_items,deleted_at timestamptz not null,deleted_by uuid);
create table restaurant_info_history(like restaurant_info,deleted_at timestamptz not null,deleted_by uuid);
create table restaurant_vats_history(like restaurant_vats,deleted_at timestamptz not null,deleted_by uuid);
create table branch_category_availability_history(like branch_category_availability,deleted_at timestamptz not null,deleted_by uuid);
create table branch_item_availability_history(like branch_item_availability,deleted_at timestamptz not null,deleted_by uuid);
create table restaurant_tables_history(like restaurant_tables,deleted_at timestamptz not null,deleted_by uuid);
create table customer_orders_history(like customer_orders,deleted_at timestamptz not null,deleted_by uuid);
create table customer_order_items_history(like customer_order_items,deleted_at timestamptz not null,deleted_by uuid);
create table restaurant_sizes_history(like restaurant_sizes,deleted_at timestamptz not null,deleted_by uuid);
create table item_sizes_history(like item_sizes,deleted_at timestamptz not null,deleted_by uuid);
create table restaurant_add_ons_history(like restaurant_add_ons,deleted_at timestamptz not null,deleted_by uuid);
create table item_add_ons_history(like item_add_ons,deleted_at timestamptz not null,deleted_by uuid);
create table customer_order_item_add_ons_history(like customer_order_item_add_ons,deleted_at timestamptz not null,deleted_by uuid);
create function archive_restaurant() returns trigger language plpgsql set search_path=ofmenu,pg_catalog as $$
begin
 insert into restaurants_history select row_.*,now(),auth.uid() from restaurants row_ where id=new.id;
 insert into users_history select row_.*,now(),auth.uid() from users row_ where restaurant_id=new.id;
 insert into user_branches_history select row_.*,now(),auth.uid() from user_branches row_ where restaurant_id=new.id;
 insert into branches_history select row_.*,now(),auth.uid() from branches row_ where rid=new.id;
 insert into restaurant_categories_history select row_.*,now(),auth.uid() from restaurant_categories row_ where rid=new.id;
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
create trigger archive_data after update of archived on restaurants for each row when(old.archived is null and new.archived is not null) execute function archive_restaurant();
do $$ declare t text; begin
 for t in select tablename from pg_tables where schemaname='ofmenu' loop
 execute format('alter table ofmenu.%I enable row level security',t);
 end loop;
end $$;
revoke all on all tables in schema ofmenu from public,anon,authenticated;

create function ofmenu.new_profile() returns trigger language plpgsql security definer set search_path='' as $$
declare handle text:=lower(trim(new.raw_user_meta_data->>'username'));
begin
 if exists(select from ofmenu.invitations where username=handle and email<>lower(new.email)) then raise exception 'reserved'; end if;
 insert into ofmenu.people(id,username,name,phone) values(new.id,coalesce(handle,'u_'||right(replace(new.id::text,'-',''),26)),left(coalesce(new.raw_user_meta_data->>'name',split_part(new.email,'@',1),'Guest'),100),left(coalesce(new.raw_user_meta_data->>'phone',''),32));
 return new;
end $$;
create trigger ofmenu_signup after insert on auth.users for each row execute function ofmenu.new_profile();
insert into people(id,name) select id,coalesce(split_part(email,'@',1),'Guest') from auth.users;

-- Validate and price an entire order inside the reservation transaction.
create function ofmenu.checkout(uid uuid, p jsonb) returns uuid language plpgsql set search_path=ofmenu,pg_catalog as $$
declare s restaurant_tables; b branches; r restaurants; i restaurant_items; l jsonb; sz jsonb; ex jsonb; q int;
 amt numeric:=0; unit numeric; result jsonb:='[]'; oid uuid:=(p->>'id')::uuid;
begin
 if exists(select from customer_orders where id=oid and customer=uid) then return oid; end if;
 select * into strict s from restaurant_tables where id=(p->>'seat')::uuid and active and holder=uid and expires>now() for update;
 select * into strict b from branches where id=s.bid and active for share;
 select * into strict r from restaurants where id=b.rid and active and archived is null for share;
 if not coalesce(jsonb_array_length(p->'lines') between 1 and 80,false) then raise exception 'invalid cart'; end if;
 for l in select value from jsonb_array_elements(p->'lines') loop
  select it.* into strict i from restaurant_items it join restaurant_categories c on c.id=it.cid
  where it.id=(l->>'id')::uuid and it.rid=r.id and it.visible and it.active and c.active
  and not exists(select from hidden h where h.bid=b.id and h.target in (it.id,it.cid)) for share of it,c;
  q:=(l->>'qty')::int;
  sz:=i.sizes->(l->>'size')::int;
  if q is null or q not between 1 and 99 or (jsonb_array_length(i.sizes)>0 and sz is null)
   or (l->>'size')::int<0 or length(coalesce(l->>'note',''))>300
   or (not i.notes and coalesce(l->>'note','')<>'') then raise exception 'invalid line'; end if;
  select coalesce(jsonb_agg(x order by n),'[]') into ex from jsonb_array_elements(i.extras) with ordinality a(x,n)
   where (n-1) in (select value::int from jsonb_array_elements_text(l->'extras'));
  if jsonb_array_length(ex) not between i.minimum and i.maximum or
     jsonb_array_length(ex) is distinct from jsonb_array_length(l->'extras') then raise exception 'invalid extras'; end if;
  select coalesce((sz->>'price')::numeric,i.price)+coalesce(sum((value->>'price')::numeric),0) into unit from jsonb_array_elements(ex);
  amt:=amt+unit*q;
  result:=result||jsonb_build_object('id',i.id,'ar',i.ar,'en',i.en,'size',sz,'extras',ex,'unit',unit,'qty',q,'note',l->>'note');
 end loop;
 if round(amt*(1+r.vat/100),2) is distinct from (p->>'total')::numeric or result is distinct from p->'quote' then raise exception 'quote changed'; end if;
 insert into customer_orders(id,customer,rid,bid,seat,label,lines,subtotal,vat,total)
 values(oid,uid,r.id,b.id,s.id,s.kind||' '||s.number,result,amt,r.vat,round(amt*(1+r.vat/100),2));
 update restaurant_tables set expires='infinity' where id=s.id;
 return oid;
end $$;

create function ofmenu.dispatch(op text,p jsonb) returns jsonb language plpgsql security definer set search_path=ofmenu,pg_catalog as $$
declare
 u people; other people; uid uuid:=auth.uid(); a boolean; m boolean; staff boolean;
 rid_ uuid:=(p->>'rid')::uuid; bid_ uuid:=(p->>'bid')::uuid; k uuid:=(p->>'id')::uuid;
 role_ text:=p->>'role'; next_ text:=p->>'status'; o customer_orders; s restaurant_tables; x jsonb; res jsonb;
begin
 -- Only verified primary email ownership can redeem an invitation.
 if exists(select from invitations) then
  with invite as (
   delete from invitations i using auth.users au where au.id=uid and lower(au.email)=i.email and au.email_confirmed_at is not null returning i.*
  ) update people v set role=i.role,rid=i.rid,bid=null,username=coalesce(i.username,v.username) from invite i where v.id=uid;
 end if;
 select * into strict u from people where id=uid and active for update;

 a:=u.role='admin'; m:=u.role='owner'; staff:=a or m or u.role='branch';
 if u.rid is not null and not exists(select from restaurants where id=u.rid and active and archived is null) then raise exception 'disabled'; end if;
 if u.bid is not null and not exists(select from branches where id=u.bid and active) then raise exception 'disabled'; end if;
 if op='load' then
  return jsonb_build_object(
   'me',to_jsonb(u),
   'restaurants',(select jsonb_agg(r order by ar) from restaurants r where a or r.id=u.rid or (not staff and active and archived is null)),
   'branches',(select jsonb_agg(b order by ar) from branches b where a or (m and b.rid=u.rid) or b.id=u.bid or
     (not staff and active and exists(select from restaurants r where r.id=b.rid and r.active and r.archived is null))),
   'categories',(select jsonb_agg(c order by pos,ar) from restaurant_categories c where a or c.rid=u.rid or (not staff and c.active and c.rid=rid_ and exists(select from restaurants r where r.id=c.rid and r.active and r.archived is null))),
   'items',(select jsonb_agg(i order by pos,ar) from restaurant_items i where a or i.rid=u.rid or
    (not staff and i.visible and i.active and i.rid=rid_ and exists(select from restaurants r where r.id=i.rid and r.active and r.archived is null)
     and exists(select from restaurant_categories c where c.id=i.cid and c.active))),
   'hidden',(select jsonb_agg(h) from hidden h join branches b on h.bid=b.id where a or (m and b.rid=u.rid) or b.id=u.bid or (not staff and h.bid=bid_ and b.active)),
   'seats',(select jsonb_agg((to_jsonb(t)-'holder')||jsonb_build_object('mine',coalesce(holder=uid and expires>now(),false),'busy',coalesce(expires>now(),false)) order by kind desc,number)
    from restaurant_tables t where a or t.bid=u.bid or (m and exists(select from branches b where b.id=t.bid and b.rid=u.rid)) or (not staff and t.bid=bid_ and active and exists(select from branches b join restaurants r on b.rid=r.id where b.id=t.bid and b.active and r.active and r.archived is null))),
   'orders',(select jsonb_agg(z order by placed desc) from (select * from customer_orders where a or (m and rid=u.rid) or bid=u.bid or customer=uid order by placed desc limit 200) z),
   'people',(select jsonb_agg(to_jsonb(v)||jsonb_build_object('email',au.email) order by v.name) from people v join auth.users au on v.id=au.id where a or (m and v.rid=u.rid) or v.bid=u.bid),
   'audit',(select jsonb_agg(z order by at desc) from (select * from audit_logs where a order by at desc limit 100) z));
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
  select * into strict o from customer_orders where id=k for update;
  if not (a or (m and u.rid=o.rid) or (u.role='branch' and u.bid=o.bid) or (o.customer=uid and o.status='pending' and next_='cancelled')) then raise exception 'denied'; end if;
  if o.status in ('completed','cancelled') or next_ is null or (next_<>'cancelled' and next_<>case o.status when 'pending' then 'accepted' when 'accepted' then 'preparing' when 'preparing' then 'ready' else 'completed' end) then raise exception 'invalid transition'; end if;
  update customer_orders set status=next_,eta=case when next_='accepted' then now()+make_interval(mins=>greatest(1,least(240,coalesce((p->>'minutes')::int,15)))) else eta end,
  timeline=timeline||jsonb_build_object('status',next_,'at',now()) where id=k;
  if next_ in ('completed','cancelled') then update restaurant_tables set holder=null,expires=null where id=o.seat; end if;
 elsif op='assign' and (a or m) then
  select v.* into strict other from people v join auth.users au on au.id=v.id
   where lower(au.email)=lower(trim(p->>'email')) and au.email_confirmed_at is not null and v.id<>uid for update of v;
  if not a and (other.role<>'customer' and (other.rid is distinct from u.rid or other.role<>'branch')
      or role_ not in ('branch','customer') or (role_='branch' and rid_ is distinct from u.rid)) then raise exception 'denied'; end if;
  if exists(select from customer_orders where customer=other.id and status not in ('completed','cancelled')) then raise exception 'active order'; end if;
  k:=other.id;
  update people set role=role_,rid=case when role_ in ('owner','branch') then rid_ end,bid=case when role_='branch' then bid_ end where id=k;
 elsif op='user_state' and (m or a) and k<>uid then
  update people set active=not active where id=k and (a or (rid=u.rid and role='branch'));
  if not found then raise exception 'denied'; end if;
 elsif op='restaurant' and (a or (m and k=u.rid)) then
  if k is null then
   insert into restaurants(ar,en) values(p->>'ar',p->>'en') returning id into k;
  else
   update restaurants set ar=p->>'ar',en=p->>'en',info=p->'info',vat=(p->>'vat')::numeric where id=k and archived is null;
  end if;
 elsif op='archive' and a then
  perform from restaurants where id=k for update;
  if exists(select from customer_orders where rid=k and status not in ('completed','cancelled')) then raise exception 'active order'; end if;
  update restaurants set archived=case when archived is null then now() end where id=k;
 elsif op='toggle' and (a or m) then
  case p->>'type'
   when 'restaurants' then
    if not a then raise exception 'denied'; end if;
    perform from restaurants where id=k for update;
    if exists(select from customer_orders where rid=k and status not in ('completed','cancelled')) then raise exception 'active order'; end if;
    update restaurants set active=not active where id=k;
   when 'branches' then
    perform from branches where id=k and (a or rid=u.rid) for update;
    if exists(select from customer_orders where bid=k and status not in ('completed','cancelled')) then raise exception 'active order'; end if;
    update branches set active=not active where id=k and (a or rid=u.rid);
   when 'categories' then update restaurant_categories set active=not active where id=k and (a or rid=u.rid);
   when 'items' then update restaurant_items set active=not active where id=k and (a or rid=u.rid);
   else raise exception 'invalid type';
  end case;
 elsif op='branch' and (a or (m and rid_=u.rid)) then
  if k is null then
   insert into branches(rid,ar,en,code,info) values(rid_,p->>'ar',p->>'en',p->>'code',p->'info') returning id into k;
  else
   update branches set ar=p->>'ar',en=p->>'en',code=p->>'code',info=p->'info' where rid=rid_ and id=k;
  end if;
 elsif op='category' and (a or (m and rid_=u.rid)) then
  if k is null then
   insert into restaurant_categories(rid,ar,en,pos) values(rid_,p->>'ar',p->>'en',(p->>'pos')::int) returning id into k;
  else
   update restaurant_categories set ar=p->>'ar',en=p->>'en',pos=(p->>'pos')::int where rid=rid_ and id=k;
  end if;
 elsif op='item' and (a or (m and rid_=u.rid)) then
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
 elsif op in ('layout','availability') and staff then
  select rid into strict rid_ from branches where id=bid_ and (a or (m and rid=u.rid) or id=u.bid) for update;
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
create function public.ofmenu_api(op text,p jsonb default '{}') returns jsonb language sql security invoker set search_path='' as $$
 select ofmenu.dispatch(op,p)
$$;
revoke execute on all functions in schema ofmenu from public,anon,authenticated;
revoke execute on function public.ofmenu_api(text,jsonb) from public,anon;
grant execute on function ofmenu.dispatch(text,jsonb), public.ofmenu_api(text,jsonb) to authenticated;

insert into storage.buckets (id,name,public,file_size_limit,allowed_mime_types) values
('menu-images','menu-images',true,4194304,array['image/jpeg','image/png','image/webp']);
create function ofmenu.can_upload(path text) returns boolean language sql stable security definer set search_path='' as $$
 select exists(select from ofmenu.people where id=auth.uid() and active and
 (role='admin' or (role='owner' and rid::text=split_part(path,'/',1))))
$$;
revoke execute on function ofmenu.can_upload(text) from public,anon;
grant execute on function ofmenu.can_upload(text) to authenticated;
create policy ofmenu_upload on storage.objects for insert to authenticated
with check (bucket_id='menu-images' and ofmenu.can_upload(name));
create function ofmenu.resolve_login(handle text) returns text language plpgsql security definer set search_path=ofmenu,pg_catalog as $$
declare mail text; tries int;
begin
 select au.email into mail from people v join auth.users au on au.id=v.id where v.username=handle and v.active and au.email_confirmed_at is not null;
 if mail is null then return null; end if;
 insert into login_limits values(handle,now(),1)
 on conflict(username) do update set
 attempts=case when login_limits.started<now()-interval '5 minutes' then 1 else login_limits.attempts+1 end,
 started=case when login_limits.started<now()-interval '5 minutes' then now() else login_limits.started end
 returning attempts into tries;
 if tries<=15 then return mail; end if;
 return null;
end $$;
create function public.ofmenu_login(handle text) returns text language sql security invoker set search_path='' as $$
 select ofmenu.resolve_login(handle)
$$;
revoke all on function ofmenu.resolve_login(text),public.ofmenu_login(text) from public,anon,authenticated;
grant usage on schema ofmenu to service_role;
grant execute on function ofmenu.resolve_login(text),public.ofmenu_login(text) to service_role;
do $$ begin
 if to_regprocedure('public.rls_auto_enable()') is not null then
 revoke execute on function public.rls_auto_enable() from public,anon,authenticated;
 end if;
end $$;
reset search_path;
