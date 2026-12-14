"use client";

import Image from "next/image";
import Link from "next/link";
import { ArrowRight, ArrowUpRight, Database, GitCompareArrows, Globe2, Play, ShieldCheck, Sparkles } from "lucide-react";
import { DemoVideo } from "./demo-video";
import { Logo } from "./ui";
import overviewPreview from "../public/adwise-preview.webp";
import "./welcome.css";

const workflows = [
  {
    icon: Database,
    title: "Bring the reports",
    detail: "Import a CSV or XLSX export and review its columns, attribution and reporting dates before it enters your workspace.",
    href: "/data",
    action: "Open data sources",
  },
  {
    icon: Sparkles,
    title: "Find the drivers",
    detail: "See how campaign mix, revenue and spend contributed to a change. Keep the underlying metrics and source records in view.",
    href: "/analyst",
    action: "Visit the analyst",
  },
  {
    icon: GitCompareArrows,
    title: "Compare budgets",
    detail: "Model a reallocation, check which limits bind, and save the scenario for review.",
    href: "/budget",
    action: "Open budget planner",
  },
];

export function Welcome({ onDemo }: { onDemo: () => void }) {
  return (
    <div className="product-site">
      <div className="product-top">
        <header className="product-nav product-container">
          <Link href="/welcome" aria-label="Adwise AI home"><Logo /></Link>
          <nav aria-label="Product navigation">
            <a href="#workflow">Workflow</a>
            <a href="#evidence">Evidence</a>
          </nav>
          <Link className="button product-nav-action" href="/">Open workspace <ArrowUpRight size={16} /></Link>
        </header>
        <main id="main-content">
          <section className="product-hero product-container">
            <div className="product-copy">
              <h1>Know where to <em>spend next.</em></h1>
              <p>Turn campaign reports into decisions you can explain. Understand changes in performance, compare budget scenarios, and review the evidence behind every recommendation.</p>
              <div className="product-actions">
                <Link className="button primary" href="/" onClick={onDemo}>Open synthetic demo <ArrowRight size={18} /></Link>
                <Link className="button" href="/new-workspace">Create a workspace</Link>
              </div>
              <div className="product-proof"><ShieldCheck size={17} /> Local workspace <span aria-hidden="true" /> Demo runs without an API key</div>
            </div>
            <DemoVideo>
              <span className="product-window" aria-hidden="true">
                <span className="window-dots"><i/><i/><i/></span>
                <span><Globe2 size={13} /> Adwise workspace</span>
                <span className="window-demo"><Play size={12} fill="currentColor" /> Watch demo <span>0:50</span></span>
              </span>
              <Image
                src={overviewPreview}
                sizes="(max-width: 850px) 100vw, 56vw"
                alt="Adwise dashboard with synthetic campaign metrics, a spend chart and recommended actions"
                loading="eager"
              />
            </DemoVideo>
          </section>
          <section id="workflow" className="product-section product-container">
            <div className="product-section-heading">
              <h2>From reports to decisions.</h2>
              <p>Review performance, investigate a finding, and plan what to fund from the same workspace.</p>
            </div>
            <div className="product-workflow">
              {workflows.map(({ icon: Icon, title, detail, href, action }) => (
                <article className="product-feature" key={href}>
                  <span className="product-feature-icon"><Icon size={22} /></span>
                  <h3>{title}</h3>
                  <p>{detail}</p>
                  <Link href={href}>{action} <ArrowUpRight size={15} /></Link>
                </article>
              ))}
            </div>
          </section>
          <section id="evidence" className="product-container product-evidence">
            <span className="product-evidence-icon"><ShieldCheck size={26} /></span>
            <div>
              <h2>Keep the evidence with the decision.</h2>
              <p>Review source reports, spending limits, and forecast assumptions before approving a recommendation.</p>
            </div>
            <Link href="/evaluation" className="button">See decision checks <ArrowRight size={16} /></Link>
          </section>
        </main>
      </div>
      <footer className="product-footer product-container">
        <Link href="/welcome" aria-label="Adwise AI home"><Logo /></Link>
        <Link href="/">Open workspace <ArrowUpRight size={15} /></Link>
      </footer>
    </div>
  );
}
