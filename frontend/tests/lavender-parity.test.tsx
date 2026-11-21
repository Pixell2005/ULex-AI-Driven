import React, { act } from "react";
import { createRoot } from "react-dom/client";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";
import ClassroomHero from "../src/components/ClassroomHero";
import ChapterCard from "../src/components/ChapterCard";
import ScoreMedallion from "../src/components/ScoreMedallion";

describe("approved classroom presentation with real values", () => {
  it.each(["A1", "A2", "B1", "B2", "C1", "C2"])("uses the supplied %s CEFR and supplied name", level => {
    const node=document.createElement("div");node.innerHTML=renderToStaticMarkup(<ClassroomHero role="student" name="Niña" level={level} subtitle="Ready to practice your English today?"/>);
    expect(node.querySelector("h1")?.textContent).toBe("Welcome back,Niña!");
    expect(node.querySelector(".classroom-book-code")?.textContent).toBe(level);
    expect(node.querySelector(".classroom-books")?.getAttribute("aria-hidden")).not.toBe("true");
    expect(node.textContent).not.toContain("Alex");
  });
  it("accepts numeric chapter numbers from the RPC without changing their value",()=>{
    const html=renderToStaticMarkup(<ChapterCard number={2} title="Chapter Two" description={null} materialCount={1} onClick={()=>{}}/>);
    expect(html).toContain("Chapter 02");expect(html).toContain("1 material");
  });
  it("does not invent a CEFR when no level is assigned",()=>{
    const html=renderToStaticMarkup(<ClassroomHero role="student" name="Mia" level={null} subtitle="Practice"/>);
    expect(html).toContain("Not assigned");expect(html).not.toContain(">B1<");
  });
  it("escapes supplied names and chapter content",()=>{
    const html=renderToStaticMarkup(<><ClassroomHero role="student" name={'<img src=x onerror=alert(1)>'} subtitle="Practice" level="B1"/><ChapterCard number="1" title={'<script>alert(1)</script>'} description="Synthetic PDF" materialCount={0} onClick={()=>{}}/></>);
    const node=document.createElement("div");node.innerHTML=html;expect(node.querySelector("script,img")).toBeNull();
  });
  it("preserves the caller's chapter navigation and supplied accessible material count",async()=>{
    const host=document.createElement("div");document.body.append(host);const root=createRoot(host),onClick=vi.fn();
    await act(async()=>root.render(<ChapterCard number="2" title="Workplace Communication" description="English for everyday conversations" materialCount={7} onClick={onClick}/>));
    expect(host.querySelector("button")?.textContent).toContain("7 materials");
    await act(async()=>host.querySelector("button")!.click());expect(onClick).toHaveBeenCalledTimes(1);
    await act(async()=>root.unmount());host.remove();
  });
  it.each([0,20,40,60,80,100])("displays the saved score %i without regrading",score=>{
    const node=document.createElement("div");node.innerHTML=renderToStaticMarkup(<ScoreMedallion score={score}/>);
    expect(node.querySelector("strong")?.textContent).toBe(score+"%");expect(node.firstElementChild?.getAttribute("style")).toContain("--classroom-score:"+score+"%");
  });
});
