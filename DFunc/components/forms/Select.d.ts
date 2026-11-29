import * as React from "react";

/** Native select with the system's chrome. */
export interface SelectProps extends Omit<React.SelectHTMLAttributes<HTMLSelectElement>, "size"> {
  size?: "sm" | "md" | "lg";
  invalid?: boolean;
}
export declare function Select(props: SelectProps): JSX.Element;
