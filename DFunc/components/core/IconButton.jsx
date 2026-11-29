import React from "react";
import { Button } from "./Button.jsx";

const S = { sm: 28, md: 36, lg: 44 };

export function IconButton({ size = "md", label, children, style, ...rest }) {
  return (
    <Button
      size={size}
      aria-label={label}
      title={label}
      style={{ width: S[size], padding: 0, ...style }}
      {...rest}
    >
      {children}
    </Button>
  );
}
