import * as React from "react";

/**
 * Text and numeric entry. Use `mono` + `suffix` for engineering quantities so
 * digits align and the unit is never typed into the value.
 * @startingPoint section="Forms" subtitle="Entrada de texto e grandezas com unidade" viewport="700x180"
 */
export interface InputProps extends Omit<React.InputHTMLAttributes<HTMLInputElement>, "size" | "prefix"> {
  size?: "sm" | "md" | "lg";
  invalid?: boolean;
  prefix?: React.ReactNode;
  suffix?: React.ReactNode;
  mono?: boolean;
}
export declare function Input(props: InputProps): JSX.Element;
