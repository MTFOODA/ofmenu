alter table ofmenu.people drop constraint people_username_check;
alter table ofmenu.people add constraint people_username_check check(username ~ '^[a-z0-9_ ]{3,32}$' and username=trim(username));
create or replace function ofmenu.dispatch(op text,p jsonb) returns jsonb language plpgsql security definer set search_path=ofmenu,pg_catalog as $$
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
   insert into restaurants(ar,en,info) values(p->>'ar',p->>'en',coalesce(p->'info','{}')) returning id into k;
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
