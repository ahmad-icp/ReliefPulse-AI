export const API = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000/api/v1";
export type CaseSummary={id:string;tracking_code:string;status:string;priority:string;district:string;locality:string;household_size:number;summary:string;version:number;created_at:string};
export async function api<T>(path:string, init?:RequestInit):Promise<T>{const response=await fetch(`${API}${path}`,init);if(!response.ok){const body=await response.json().catch(()=>({error:{message:"Request failed"}}));throw new Error(body.error?.message??"Request failed")}return response.json()}
