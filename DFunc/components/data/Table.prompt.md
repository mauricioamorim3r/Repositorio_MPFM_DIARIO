Tabular data. Always mark measurement columns `numeric` so figures align.

```jsx
<Table dense columns={[{key:"tag",header:"Tag"},{key:"q",header:"Vazão",numeric:true,align:"right"}]} rows={rows} />
```

Right-align numeric columns. Units belong in the header, not in every cell.
