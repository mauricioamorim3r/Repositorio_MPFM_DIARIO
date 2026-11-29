import * as React from "react";

/**
 * Primary action control. Navy = structural/confirm, red accent = the one
 * emphasised action per view, secondary/ghost for everything else.
 * @startingPoint section="Core" subtitle="Ações em cinco variantes e três tamanhos" viewport="700x220"
 */
export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: "primary" | "accent" | "secondary" | "ghost" | "danger";
  size?: "sm" | "md" | "lg";
  block?: boolean;
  iconLeft?: React.ReactNode;
  iconRight?: React.ReactNode;
  children?: React.ReactNode;
}
export declare function Button(props: ButtonProps): JSX.Element;
