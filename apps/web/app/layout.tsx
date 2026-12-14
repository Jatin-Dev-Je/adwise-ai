import type { Metadata } from "next";
import "@fontsource-variable/inter";
import "@fontsource-variable/manrope";
import "./styles.css";
import "./workspace-features.css";
import { WorkspaceApp } from "./workspace";

export const metadata: Metadata = {
  title: "Adwise AI | Campaign workspace",
  description: "Understand campaign performance, compare budget scenarios, and trace recommendations to the underlying evidence.",
  applicationName: "Adwise AI",
};

export default function Layout({children}: Readonly<{children: React.ReactNode}>) {
  return <html lang="en"><body><WorkspaceApp />{children}</body></html>;
}
