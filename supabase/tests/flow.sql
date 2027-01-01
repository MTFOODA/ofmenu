-- Run only within a disposable test transaction, never against user accounts.
insert into auth.users(id,email,email_confirmed_at)
select ('00000000-0000-0000-0000-00000000000'||n)::uuid,'test'||n||'@example.invalid',now() from generate_series(1,5) n;
insert into auth.sessions select id,id from auth.users;
insert into ofmenu.invitations(email,username,role,rid) values ('test1@example.invalid','first admin','admin',null);
set local role authenticated;
do $$ begin
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000001',true);
 assert public.ofmenu_api('load')#>>'{me,step}'='password';
 begin perform public.ofmenu_api('finish_setup');raise exception 'bypass';exception when raise_exception then if sqlerrm<>'complete setup first' then raise;end if;end;
end $$;
reset role;
update auth.users set encrypted_password='mock-auth-change';
set local role authenticated;
do $$ begin
 for n in 1..5 loop
  perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-00000000000'||n,true);
  assert public.ofmenu_api('load')#>>'{me,step}'='google';
  perform public.ofmenu_api('finish_setup');
 end loop;
end $$;
reset role;
set local role service_role;
do $$ begin assert public.ofmenu_login('first admin') is null; end $$;
reset role;
set local role authenticated;
do $test$
declare rid uuid; bid uuid; cid uuid; iid uuid; sid uuid; chair uuid; oid uuid:=gen_random_uuid(); ctx jsonb; data jsonb;
begin
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000001',true);
 assert public.ofmenu_api('load')#>>'{me,username}'='first admin';
 rid:=(public.ofmenu_api('restaurant','{"ar":"مطعم","en":"Cafe"}')->>'id')::uuid;
 ctx:=jsonb_build_object('rid',rid);
 perform public.ofmenu_api('assign',ctx||'{"email":"test2@example.invalid","role":"owner"}'::jsonb);
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000002',true);
 perform public.ofmenu_api('restaurant',jsonb_build_object('id',rid,'ar','مطعم','en','Cafe','info','{}'::jsonb,'vat',14));
 bid:=(public.ofmenu_api('branch',ctx||'{"ar":"أ","en":"A","code":"A","info":{}}'::jsonb)->>'id')::uuid;
 ctx:=ctx||jsonb_build_object('bid',bid);
 perform public.ofmenu_api('assign',ctx||'{"email":"test3@example.invalid","role":"branch"}'::jsonb);
 cid:=(public.ofmenu_api('category',ctx||'{"ar":"طعام","en":"Food","pos":1}'::jsonb)->>'id')::uuid;
 iid:=(public.ofmenu_api('item',ctx||jsonb_build_object('cid',cid)||'{"ar":"فطيرة","en":"Pie","price":10,"pos":1,"sizes":[{"ar":"كبير","price":20}],"extras":[{"ar":"جبنة","price":2}],"minimum":1,"maximum":1,"visible":true,"notes":true}'::jsonb)->>'id')::uuid;
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000003',true);
 perform public.ofmenu_api('layout',ctx||'{"table":3,"chair":2}'::jsonb);
 select (e->>'id')::uuid into strict sid from jsonb_array_elements(public.ofmenu_api('load',ctx)->'seats') e where e->>'kind'='table' and e->>'number'='1';
 select (e->>'id')::uuid into strict chair from jsonb_array_elements(public.ofmenu_api('load',ctx)->'seats') e where e->>'kind'='chair' and e->>'number'='1';
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000004',true);
 assert not public.ofmenu_api('load',ctx) ?| array['items','categories','hidden'];
 assert jsonb_array_length(public.ofmenu_api('load',ctx)->'seats')=3;
 begin perform public.ofmenu_api('reserve',jsonb_build_object('id',chair)); raise exception 'chair accepted'; exception when raise_exception then if sqlerrm<>'denied' then raise; end if; end;
 perform public.ofmenu_api('reserve',jsonb_build_object('id',sid));
 assert jsonb_array_length(public.ofmenu_api('load',ctx)->'items')=1;
 assert not public.ofmenu_api('load',ctx||jsonb_build_object('bid',gen_random_uuid())) ? 'items';
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000005',true);
 assert not public.ofmenu_api('load',ctx) ? 'items';
 begin perform public.ofmenu_api('reserve',jsonb_build_object('id',sid)); raise exception 'duplicate reservation'; exception when raise_exception then if sqlerrm<>'busy' then raise; end if; end;
 begin perform public.ofmenu_api('assign',ctx||'{"role":"admin","email":"test4@example.invalid"}'::jsonb); raise exception 'escalation'; exception when raise_exception then if sqlerrm<>'denied' then raise; end if; end;
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000004',true);
 data:=jsonb_build_object('id',oid,'seat',sid,'total',50.16,'lines',jsonb_build_array(jsonb_build_object('id',iid,'qty',2,'size',0,'extras',array[0])),
 'quote',jsonb_build_array(jsonb_build_object('id',iid)||'{"ar":"فطيرة","en":"Pie","size":{"ar":"كبير","price":20},"extras":[{"ar":"جبنة","price":2}],"unit":22,"qty":2,"note":null}'::jsonb));
 begin perform public.ofmenu_api('checkout',data||'{"total":1}'::jsonb); raise exception 'forged price'; exception when raise_exception then if sqlerrm<>'quote changed' then raise; end if; end;
 begin perform public.ofmenu_api('checkout',data||jsonb_build_object('bid',gen_random_uuid())); raise exception 'wrong branch'; exception when raise_exception then if sqlerrm<>'denied' then raise; end if; end;
 data:=data||jsonb_build_object('bid',bid);
 perform public.ofmenu_api('checkout',data);
 perform public.ofmenu_api('checkout',data);
 assert jsonb_array_length(public.ofmenu_api('load',ctx)->'orders')=1;
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000005',true);
 assert public.ofmenu_api('load',ctx)->'orders'='null'::jsonb;
 begin perform public.ofmenu_api('advance',jsonb_build_object('id',oid,'status','cancelled')); raise exception 'unauthorized cancellation'; exception when raise_exception then if sqlerrm<>'denied' then raise; end if; end;
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000003',true);
 begin perform public.ofmenu_api('advance',jsonb_build_object('id',oid,'status','ready')); raise exception 'skipped state'; exception when raise_exception then if sqlerrm<>'invalid transition' then raise; end if; end;
 perform public.ofmenu_api('advance',jsonb_build_object('id',oid,'status',v)) from unnest(array['accepted','preparing','ready','completed']) v;
 assert public.ofmenu_api('load',ctx)#>>'{seats,0,busy}'='false';
 assert jsonb_array_length(public.ofmenu_api('load',ctx)#>'{orders,0,timeline}')=5;
 perform public.ofmenu_api('availability',ctx||jsonb_build_object('id',iid,'available',false));
 perform public.ofmenu_api('availability',ctx||jsonb_build_object('id',iid,'available',true));
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000001',true);
 assert (public.ofmenu_api('load')#>>'{restaurants,0,customers}')::int=1;
 assert not public.ofmenu_api('load') ?| array['people','branches','orders','audit','items','attendance'];
 begin perform public.ofmenu_api('archive',jsonb_build_object('id',rid));raise exception 'archive bypass';exception when raise_exception then if sqlerrm<>'denied' then raise;end if;end;
end $test$;
reset role;
savepoint menu_cases;
\ir menu.sql
rollback to savepoint menu_cases;
savepoint access_cases;
\ir access.sql
rollback to savepoint access_cases;
-- The archive trigger remains available for privileged database maintenance only.
update ofmenu.restaurants set archived=now();
do $$ begin
 assert (select count(*)=1 from ofmenu.customer_order_item_add_ons_history);
 assert (select count(*)=5 from ofmenu.order_status_history);
 assert (select count(*)=1 from ofmenu.customer_sessions where completed_at is not null);
end $$;
select 'OFMenu flow passed';
