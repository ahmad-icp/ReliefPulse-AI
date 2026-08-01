import {afterEach,describe,expect,it,vi} from "vitest";
import {api} from "./lib";

afterEach(()=>vi.restoreAllMocks());
describe("API client",()=>{it("returns typed JSON",async()=>{vi.stubGlobal("fetch",vi.fn().mockResolvedValue(new Response(JSON.stringify({status:"alive"}),{status:200,headers:{"Content-Type":"application/json"}})));await expect(api<{status:string}>("/health/live")).resolves.toEqual({status:"alive"})});it("surfaces safe API errors",async()=>{vi.stubGlobal("fetch",vi.fn().mockResolvedValue(new Response(JSON.stringify({error:{message:"Unavailable"}}),{status:503})));await expect(api("/health/ready")).rejects.toThrow("Unavailable")})});
