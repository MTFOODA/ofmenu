-- Caller rolls back these fixtures before continuing the report tests.
insert into auth.users(id,email)
select ('00000000-0000-0000-0000-00000000000'||n)::uuid,'test'||n||'@example.invalid' from generate_series(6,7) n;
update ofmenu.people set password_ready=true,setup_complete=true where role='customer';
insert into ofmenu.customer_orders(id,customer,rid,bid,seat,label,lines,subtotal,vat,total,status)
select '11111111-1111-1111-1111-111111111111','00000000-0000-0000-0000-000000000006',rid,bid,seat,label,'[]',10,14,11.4,'pending'
from ofmenu.customer_orders limit 1;
insert into ofmenu.restaurant_tables(bid,kind,number) select id,'table',1 from ofmenu.branches where code='B';
insert into ofmenu.customer_orders(id,customer,rid,bid,seat,label,lines,subtotal,vat,total,status)
select gen_random_uuid(),'00000000-0000-0000-0000-000000000006',b.rid,b.id,t.id,'table 1','[]',10,14,11.4,'completed'
from ofmenu.branches b join ofmenu.restaurant_tables t on t.bid=b.id where b.code='B';

set local role authenticated;
do $$
declare d jsonb; p jsonb:='{"id":"11111111-1111-1111-1111-111111111111"}';
begin
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000001',true);
 d:=public.ofmenu_api('load')#>'{restaurants,0}';
 assert d->>'customers'='2';
 assert d->'locations'='[{"ar":"أ","en":"A","customers":2},{"ar":"ب","en":"B","customers":1}]'::jsonb;
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000002',true);
 d:=public.ofmenu_api('load');
 assert d#>>'{summary,0,customers}'='2';
 assert d#>>'{summary,0,waiting}'='1' and d#>>'{summary,0,in_progress}'='0';
 assert jsonb_array_length(d#>'{summary,0,waiting_numbers}')=1;
 assert d#>>'{summary,1,waiting}'='0';
 assert d#>>'{summary,1,completed}'='1';
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000003',true);
 assert public.ofmenu_api('load')#>>'{branch_day,orders}'='2';
 perform public.ofmenu_api('advance',p||'{"status":"accepted","minutes":12}'::jsonb);
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000002',true);
 d:=public.ofmenu_api('load');
 assert d#>>'{summary,0,waiting}'='0' and d#>>'{summary,0,in_progress}'='1';
 assert jsonb_array_length(d#>'{summary,0,progress_numbers}')=1;
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000006',true);
 assert public.ofmenu_api('load')#>'{me,welcomed_at}'='null'::jsonb;
 perform public.ofmenu_api('welcome');
 d:=public.ofmenu_api('load');
 assert d#>>'{me,welcomed_at}' is not null;
 assert exists(select from jsonb_array_elements(d->'orders') o where (o->>'eta')::timestamptz=now()+interval '12 minutes');
 perform pg_temp.denied('ask_delay',p);
 assert (select count(*) from public.ofmenu_order_signals)=1;
end $$;
reset role;
update ofmenu.customer_orders set eta=now()-interval '1 second' where status='accepted';
set local role authenticated;
do $$
declare p jsonb:='{"id":"11111111-1111-1111-1111-111111111111","answer":"Fresh batch"}'; n int;
begin
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000007',true);
 perform pg_temp.denied('ask_delay',p);
 assert (select count(*) from public.ofmenu_order_signals)=0;
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000006',true);
 perform public.ofmenu_api('ask_delay',p);
 perform public.ofmenu_api('ask_delay',p);
 foreach n in array array[1,2,4,5,6,7] loop
  perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-00000000000'||n,true);
  perform pg_temp.denied('reply_delay',p);
 end loop;
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000005',true);
 assert public.ofmenu_api('load')#>>'{branch_day,orders}'='1';
 assert not exists(select from jsonb_array_elements(public.ofmenu_api('load')->'orders') e where e ? 'asked_at');
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000003',true);
 assert exists(select from jsonb_array_elements(public.ofmenu_api('load')->'orders') e where e ? 'asked_at' and not e ? 'customer');
 perform public.ofmenu_api('reply_delay',p);
 perform pg_temp.denied('reply_delay',p);
 perform public.ofmenu_api('advance',p||jsonb_build_object('status',v)) from unnest(array['preparing','ready','completed']) v;
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000006',true);
 perform pg_temp.denied('ask_delay',p);
 assert exists(select from jsonb_array_elements(public.ofmenu_api('load')->'orders') e
  where e->>'answer'='Fresh batch' and e->>'status'='completed' and not e ? 'answered_by');
end $$;
reset role;
do $$ begin
 assert (select count(*) from ofmenu.audit_logs where action='ask_delay')=1;
 assert not has_function_privilege('authenticated','ofmenu.dispatch_base(text,jsonb)','execute');
 assert not has_table_privilege('authenticated','public.ofmenu_order_signals','insert');
end $$;
select 'OFMenu tracking and privacy passed';
