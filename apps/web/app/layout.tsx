import type { Metadata } from "next";
import "./styles.css";
import { WorkspaceApp } from "./workspace";

export const metadata: Metadata = {
  title: "Adwise AI | Campaign workspace",
  description: "Evidence-backed advertising analytics and budget decisions.",
};

export default function Layout({children}: Readonly<{children: React.ReactNode}>) {
  return <html lang="en"><body><WorkspaceApp />{children}</body></html>;
}
