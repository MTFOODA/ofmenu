-- A password change observed by Auth unlocks the optional identity step.
-- Client-supplied profile metadata cannot complete either step.
alter table ofmenu.people add column password_ready boolean not null default false,
 add column setup_complete boolean not null default false;
create function ofmenu.password_changed() returns trigger
language plpgsql security definer set search_path='' as $$
begin
 update ofmenu.people set password_ready=true where id=new.id and not password_ready;
 return new;
end $$;
revoke all on function ofmenu.password_changed() from public,anon,authenticated;
create trigger ofmenu_password_changed after update of encrypted_password on auth.users
 for each row when (old.encrypted_password is distinct from new.encrypted_password
 and coalesce(new.encrypted_password,'')<>'') execute function ofmenu.password_changed();

alter function ofmenu.dispatch(text,jsonb) rename to dispatch_ready;
revoke all on function ofmenu.dispatch_ready(text,jsonb) from public,anon,authenticated;
create function ofmenu.dispatch(op text,p jsonb) returns jsonb
language plpgsql security definer set search_path='' as $$
declare person ofmenu.people;
begin
 select * into strict person from ofmenu.people where id=auth.uid() and active for update;
 if not person.setup_complete then
  if op='load' then
   return jsonb_build_object('me',jsonb_build_object(
     'id',person.id,'name',person.name,'username',person.username,
     'step',case when person.password_ready then 'google' else 'password' end));
  end if;
  if op<>'finish_setup' or not person.password_ready or op is null then
   raise exception 'complete setup first';
  end if;
  update ofmenu.people set setup_complete=true where id=person.id;
  return '{}'::jsonb;
 end if;
 return ofmenu.dispatch_ready(op,p);
end $$;
revoke all on function ofmenu.dispatch(text,jsonb) from public,anon;
grant execute on function ofmenu.dispatch(text,jsonb) to authenticated;
create or replace function public.ofmenu_api(op text,p jsonb default '{}') returns jsonb
language sql security invoker set search_path='' as $$
 select ofmenu.dispatch(op,p)
$$;
create or replace function ofmenu.can_upload(path text) returns boolean
language sql stable security definer set search_path='' as $$
 select exists(select from ofmenu.people where id=auth.uid() and active and setup_complete and
 (role='admin' or (role='owner' and rid::text=split_part(path,'/',1))))
$$;
