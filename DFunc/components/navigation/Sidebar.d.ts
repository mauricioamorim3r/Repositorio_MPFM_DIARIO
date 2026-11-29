import * as React from "react";

export interface SidebarItem { id: string; label: React.ReactNode; meta?: React.ReactNode; }
export interface SidebarGroup { label?: React.ReactNode; items: SidebarItem[]; }

/** Left navigation rail for application shells; active item carries the red edge. */
export interface SidebarProps extends React.HTMLAttributes<HTMLElement> {
  groups?: SidebarGroup[];
  activeId?: string;
  onSelect?: (id: string) => void;
  footer?: React.ReactNode;
  width?: number;
}
export declare function Sidebar(props: SidebarProps): JSX.Element;
