// Resolve a username server-side. Never send another account's email to a client.
const headers = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type, x-supabase-api-version",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
  "Cache-Control": "no-store",
};
Deno.serve(async (req) => {
  if (req.method === "OPTIONS") return new Response(null,{headers});
  const start = Date.now();
  const deny = async () => {
    await new Promise(resolve => setTimeout(resolve, Math.max(0, 800-Date.now()+Math.random()*200)));
    return Response.json({error:"Invalid credentials"}, {status:401,headers});
  };
  try {
    if (req.method !== "POST") return deny();
    const {username,password} = await req.json();
    if (typeof username !== "string" || !/^[a-z0-9_ ]{3,32}$/.test(username) ||
        typeof password !== "string" || password.length > 512) return deny();
    const url = Deno.env.get("SUPABASE_URL")!;
    const service = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!;
    const lookup = await fetch(url+"/rest/v1/rpc/ofmenu_login",{
      method:"POST",headers:{"Content-Type":"application/json",apikey:service,Authorization:"Bearer "+service},
      body:JSON.stringify({handle:username})
    });
    if (!lookup.ok) return deny();
    const email = await lookup.json();
    if (!email) return deny();
    const auth = await fetch(url+"/auth/v1/token?grant_type=password",{
      method:"POST",headers:{"Content-Type":"application/json",apikey:Deno.env.get("SUPABASE_ANON_KEY")!},
      body:JSON.stringify({email,password})
    });
    if (!auth.ok) return deny();
    const session = await auth.json();
    return Response.json({refresh_token:session.refresh_token},{headers});
  } catch {
    return deny();
  }
});
