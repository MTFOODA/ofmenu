-- Exercise the API as multiple authenticated principals. No direct grants on private data.
create function pg_temp.denied(action text,args jsonb) returns void language plpgsql as $$
begin
 perform public.ofmenu_api(action,args);
 raise exception 'unexpected access to %',action;
exception when raise_exception then
 if sqlerrm<>'denied' then raise; end if;
end $$;
set local role authenticated;
do $$
declare r uuid; b uuid; b2 uuid; employee uuid; oid uuid; d jsonb; ctx jsonb;
begin
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000001',true);
 d:=public.ofmenu_api('load');
 r:=(d#>>'{restaurants,0,id}')::uuid;
 assert not (d#>'{restaurants,0}') ?| array['info','vat','orders','people','branches'];
 perform pg_temp.denied('branch',jsonb_build_object('rid',r));
 perform pg_temp.denied('assign',jsonb_build_object('rid',r,'role','admin','email','test5@example.invalid'));
 perform public.ofmenu_api('restaurant',jsonb_build_object('id',r,'ar','جديد','en','New','vat',99));
 perform public.ofmenu_api('assign',jsonb_build_object('rid',r,'role','owner','email','new@example.invalid','username','new manager'));
 d:=public.ofmenu_api('load');
 assert d#>>'{restaurants,0,pending,0,username}'='new manager';
 perform public.ofmenu_api('revoke_invitation',jsonb_build_object('id',d#>>'{restaurants,0,pending,0,id}'));

 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000002',true);
 d:=public.ofmenu_api('load');
 assert not d ? 'orders';
 assert (d#>>'{restaurants,0,vat}')::numeric=14;
 b:=(d#>>'{branches,0,id}')::uuid;
 b2:=(public.ofmenu_api('branch',jsonb_build_object('rid',r,'ar','ب','en','B','code','B','info','{}'::jsonb))->>'id')::uuid;
 ctx:=jsonb_build_object('rid',r,'bid',b);
 perform public.ofmenu_api('assign',jsonb_build_object('rid',r,'bid',b2,'role','branch','email','test5@example.invalid'));
 perform pg_temp.denied('layout',ctx);
 perform pg_temp.denied('availability',ctx);
 assert (d#>>'{summary,0,sales}')::numeric=44;
 assert d#>>'{summary,0,profit}' is null;
 perform public.ofmenu_api('daily_cost',ctx||'{"cost":17.5}'::jsonb);
 assert (public.ofmenu_api('load')#>>'{summary,0,profit}')::numeric=26.5;

 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000003',true);
 d:=public.ofmenu_api('load',jsonb_build_object('bid',b2));
 assert d#>>'{branches,0,id}'=b::text and jsonb_array_length(d->'branches')=1;
 assert not d ?| array['attendance','summary','audit'];
 assert not (d#>'{restaurants,0}') ?| array['vat','info'];
 assert jsonb_array_length(d->'people')=1;
 oid:=(d#>>'{orders,0,id}')::uuid;
 perform pg_temp.denied('layout',jsonb_build_object('bid',b2));
 perform pg_temp.denied('assign',ctx||'{"role":"branch","email":"test4@example.invalid"}'::jsonb);
 perform pg_temp.denied('daily_cost',ctx);
 perform pg_temp.denied('item',ctx);
 employee:=(public.ofmenu_api('assign',ctx||'{"role":"employee","email":"test4@example.invalid"}'::jsonb)->>'id')::uuid;
 perform public.ofmenu_api('sign_out');
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000005',true);
 d:=public.ofmenu_api('load',ctx);
 assert d->'orders'='null'::jsonb;
 perform pg_temp.denied('advance',jsonb_build_object('id',oid,'status','cancelled'));
 perform pg_temp.denied('user_state',jsonb_build_object('id',employee));
 perform pg_temp.denied('availability',ctx);
 perform set_config('request.jwt.claim.sub',employee::text,true);
 d:=public.ofmenu_api('load');
 assert not d ?| array['attendance','summary','people','seats','items','audit'];
 assert jsonb_array_length(d->'orders')=1;
 perform pg_temp.denied('layout',ctx);
 perform pg_temp.denied('assign',ctx||'{"role":"branch","email":"test4@example.invalid"}'::jsonb);
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000002',true);
 perform pg_temp.denied('advance',jsonb_build_object('id',oid,'status','cancelled'));
 assert jsonb_array_length(public.ofmenu_api('load')->'attendance')>=2;
 perform public.ofmenu_api('assign',jsonb_build_object('rid',r,'bid',b2,'role','employee','email','test4@example.invalid'));
 perform set_config('request.jwt.claim.sub',employee::text,true);
 d:=public.ofmenu_api('load',ctx);
 assert d#>>'{me,bid}'=b2::text and d->'orders'='null'::jsonb;
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000003',true);
 perform pg_temp.denied('user_state',jsonb_build_object('id',employee));
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000001',true);
 perform pg_temp.denied('advance',jsonb_build_object('id',oid,'status','cancelled'));
 perform pg_temp.denied('user_state',jsonb_build_object('id',employee));
 perform public.ofmenu_api('toggle',jsonb_build_object('type','restaurants','id',r));
 perform set_config('request.jwt.claim.sub',employee::text,true);
 begin
  perform public.ofmenu_api('load');
  raise exception 'disabled restaurant accessible';
 exception when raise_exception then if sqlerrm<>'disabled' then raise; end if; end;
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000001',true);
 perform public.ofmenu_api('toggle',jsonb_build_object('type','restaurants','id',r));
end $$;
reset role;
savepoint tracking;
\ir tracking.sql
rollback to savepoint tracking;
do $$
declare r uuid;b uuid;employee uuid:=gen_random_uuid();lo timestamptz:='2020-01-01 00:00:00+02';result jsonb;
begin
 select rid,id into strict r,b from ofmenu.branches where code='A';
 insert into ofmenu.attendance(employee,employee_name,rid,bid,session_id,started,last_seen,ended,reason)
 values(employee,'X',r,b,gen_random_uuid(),lo-interval '2 hours',lo+interval '3 hours',lo+interval '3 hours','logout'),
 (employee,'X',r,b,gen_random_uuid(),lo+interval '2 hours',lo+interval '4 hours',lo+interval '4 hours','logout'),
 (employee,'X',r,b,gen_random_uuid(),lo+interval '10 hours',lo+interval '11 hours',null,null);
 result:=ofmenu.workday(r,lo,lo+interval '1 day');
 assert (result#>>'{0,seconds}')::int=18000;
 assert result#>>'{0,sessions,2,state}'='disconnected';
 -- The report must include orders beyond the UI history cap and ignore cancelled sales.
 insert into ofmenu.customer_orders(id,customer,rid,bid,seat,label,lines,subtotal,vat,total,status,placed)
 select gen_random_uuid(),o.customer,r,b,o.seat,o.label,'[]',10,14,11.4,case when n=1 then 'cancelled' else 'completed' end,lo
 from ofmenu.customer_orders o cross join generate_series(1,205) n where o.bid=b limit 205;
 result:=ofmenu.daily_summary(r,'2020-01-01');
 assert (result#>>'{0,orders}')::int=205;
 assert (result#>>'{0,cancelled}')::int=1 and (result#>>'{0,completed}')::int=204;
 assert (result#>>'{0,sales}')::numeric=2040;
 assert jsonb_array_length(result#>'{0,completed_numbers}')=204;
 assert jsonb_array_length(result#>'{0,cancelled_numbers}')=1;
 assert (result#>>'{1,orders}')::int=0;
end $$;
select 'OFMenu access and reports passed';
