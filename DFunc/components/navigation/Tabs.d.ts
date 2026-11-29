import * as React from "react";
import { NavItem } from "./Navbar";

/**
 * In-page section switch — underline for content views, segmented for filters.
 * @startingPoint section="Navigation" subtitle="Abas sublinhadas e controle segmentado" viewport="700x140"
 */
export interface TabsProps extends React.HTMLAttributes<HTMLDivElement> {
  items?: NavItem[];
  activeId?: string;
  onSelect?: (id: string) => void;
  variant?: "underline" | "segmented";
}
export declare function Tabs(props: TabsProps): JSX.Element;
