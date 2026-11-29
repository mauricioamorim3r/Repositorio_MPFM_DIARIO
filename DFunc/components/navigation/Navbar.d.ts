import * as React from "react";

export interface NavItem { id: string; label: React.ReactNode; }

/**
 * Application header: red brand block, wordmark, primary sections, actions.
 * @startingPoint section="Navigation" subtitle="Cabeçalho de aplicação" viewport="700x100"
 */
export interface NavbarProps extends React.HTMLAttributes<HTMLElement> {
  brand?: React.ReactNode;
  /** Path to the supplied logo. When set, it replaces the red block + wordmark. */
  logoSrc?: string;
  logoHeight?: number;
  subtitle?: React.ReactNode;
  items?: NavItem[];
  activeId?: string;
  onSelect?: (id: string) => void;
  actions?: React.ReactNode;
}
export declare function Navbar(props: NavbarProps): JSX.Element;
