-- Exercise the same payload as the manager form, with no branch selected.
set local role authenticated;
do $$
declare r uuid; cid uuid; iid uuid; p jsonb; saved jsonb;
begin
 perform set_config('request.jwt.claim.sub','00000000-0000-0000-0000-000000000002',true);
 r:=(public.ofmenu_api('load')#>>'{me,rid}')::uuid;
 cid:=(public.ofmenu_api('category',jsonb_build_object('rid',r,'ar','مشروبات','en','Drinks','kind','drink','pos',0))->>'id')::uuid;
 assert exists(select from jsonb_array_elements(public.ofmenu_api('load')->'categories') x where x->>'id'=cid::text and x->>'kind'='drink');
 p:=jsonb_build_object('cid',cid,'rid',r,'bid',null)||'{
 "ar":"قهوة","en":"Coffee","description":"","description_en":"","price":250,"pos":0,
 "sizes":[{"ar":"صغير","en":"Small","price":250},{"ar":"وسط","en":"Medium","price":300},{"ar":"كبير","en":"Large","price":350}],
 "extras":[{"ar":"حليب","en":"Milk","price":0}],"minimum":0,"maximum":1,"notes":true,"visible":true}'::jsonb;
 iid:=(public.ofmenu_api('item',p)->>'id')::uuid;
 select x into strict saved from jsonb_array_elements(public.ofmenu_api('load')->'items') x where x->>'id'=iid::text;
 assert saved->'sizes'=p->'sizes' and saved->'extras'=p->'extras';
 perform public.ofmenu_api('item',p||jsonb_build_object('id',iid,'price',50.5,'sizes','[]'::jsonb,'extras','[]'::jsonb,'maximum',0));
 assert exists(select from jsonb_array_elements(public.ofmenu_api('load')->'items') x where x->>'id'=iid::text and x->'sizes'='[]'::jsonb and (x->>'price')::numeric=50.5);
 for saved in select value from jsonb_array_elements('[{"ar":"Coffee"},{"ar":"قهوة٢"},{"en":"Coffee!"},{"en":"Teaق"},{"description":"abc"},{"extras":[{"ar":"شوكولاتة!","price":1}]}]') loop
  begin
   perform public.ofmenu_api('item',p||saved);
   raise exception 'invalid field accepted';
  exception when raise_exception then if sqlerrm<>'invalid menu text' then raise; end if;
  end;
 end loop;
end $$;
reset role;
select 'Menu saving and validation passed';
