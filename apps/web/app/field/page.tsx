"use client";

import { useEffect, useState } from "react";
import { api } from "@/lib";

type Assignment = {id:string;case_id:string;center_id:string;team_id:string;status:string;version:number;created_at:string};
const nextStatus: Record<string,string|undefined> = {ASSIGNED:"IN_PROGRESS",IN_PROGRESS:"DELIVERED",DELIVERED:"CLOSED"};

export default function FieldView(){
  const [token,setToken]=useState(""); const [items,setItems]=useState<Assignment[]>([]); const [error,setError]=useState("");
  async function load(activeToken:string){try{setItems(await api<Assignment[]>("/assignments",{headers:{Authorization:`Bearer ${activeToken}`}}))}catch(caught){setError(caught instanceof Error?caught.message:"Unable to load assignments")}}
  useEffect(()=>{const saved=localStorage.getItem("rp_field_token")??"";setToken(saved);if(saved)void load(saved)},[]);
  async function login(event:React.FormEvent<HTMLFormElement>){event.preventDefault();const data=new FormData(event.currentTarget);try{const result=await api<{access_token:string}>("/auth/login",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({email:data.get("email"),password:data.get("password")})});localStorage.setItem("rp_field_token",result.access_token);setToken(result.access_token);await load(result.access_token)}catch(caught){setError(caught instanceof Error?caught.message:"Sign in failed")}}
  async function advance(item:Assignment){const target=nextStatus[item.status];if(!target)return;try{await api(`/assignments/${item.id}/status`,{method:"POST",headers:{Authorization:`Bearer ${token}`,"Content-Type":"application/json","Idempotency-Key":crypto.randomUUID()},body:JSON.stringify({version:item.version,status:target,reason:`Field responder confirmed ${target.toLowerCase().replaceAll("_"," ")}`})});await load(token)}catch(caught){setError(caught instanceof Error?caught.message:"Update failed")}}
  if(!token)return <section className="page"><p className="eyebrow">Field operations</p><h1>Responder sign in</h1><form className="panel" onSubmit={login}><div className="field"><label>Email</label><input name="email" type="email" defaultValue="responder@reliefpulse.local" required/></div><br/><div className="field"><label>Password</label><input name="password" type="password" required/></div><div className="actions"><button className="btn primary">Open assignments</button></div>{error&&<p className="error">{error}</p>}</form></section>;
  return <section className="page"><p className="eyebrow">Mobile field view</p><h1>Active assignments</h1><div className="queue">{!items.length&&<div className="panel"><h2>No assignments</h2><p className="muted">Approved dispatches will appear here.</p></div>}{items.map(item=><article className="case-row" key={item.id}><div><span className="badge">{item.status.replaceAll("_"," ")}</span><h2>Case {item.case_id.slice(0,8)}</h2><p className="muted">Assignment {item.id.slice(0,8)} · Updated with optimistic version {item.version}</p></div>{nextStatus[item.status]&&<button className="btn primary" onClick={()=>void advance(item)}>Mark {nextStatus[item.status]?.replaceAll("_"," ").toLowerCase()}</button>}</article>)}</div>{error&&<p className="error" role="alert">{error}</p>}</section>;
}
