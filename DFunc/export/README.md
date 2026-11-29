# Nordkraft Design System — pacote de exportação

Três arquivos, sem build step, para usar o sistema em qualquer aplicativo React (ou como referência visual em qualquer stack).

## Conteúdo

- `styles.css` — todos os tokens (cor, tipografia, espaçamento, elevação, movimento, tema escuro) e os resets base, num único arquivo.
- `nordkraft-bundle.jsx` — os 18 componentes (`Button`, `Card`, `Table`, `KpiCard`, `Chart`, `Navbar`, `Dialog`...) num único arquivo, expostos em `window.Nordkraft`.
- `index.html` — exemplo mínimo de uso, funciona abrindo o arquivo direto no navegador.

## Como referenciar em outro aplicativo

```html
<link rel="stylesheet" href="styles.css">
<script src="https://unpkg.com/react@18/umd/react.development.js"></script>
<script src="https://unpkg.com/react-dom@18/umd/react-dom.development.js"></script>
<script src="https://unpkg.com/@babel/standalone/babel.min.js"></script>
<script>
  // Babel-standalone's automatic JSX runtime needs react/jsx-runtime, which
  // isn't present with plain UMD React — transform with the classic runtime.
  fetch("nordkraft-bundle.jsx").then(r => r.text()).then(src => {
    new Function(Babel.transform(src, { presets: [["react", { runtime: "classic" }]] }).code)();
  });
</script>
```

```jsx
const { Button, Card, KpiCard } = window.Nordkraft;
<Card title="Ponto FQI-2201"><KpiCard label="Vazão" value="1 284,60" unit="m³/d" /></Card>
```

See `index.html` for the full pattern, including running your own JSX the same way.

## Em um app com build (Vite, CRA, Next)

O bundle é JSX puro sem `import`/`export` — cole o conteúdo de cada componente em arquivos `.jsx` do seu projeto e adicione `export` antes de cada `function` (é a única mudança). Os tokens em `styles.css` funcionam sem alteração; importe o arquivo uma vez na raiz do app.

## Limitações desta forma de exportação

- `nordkraft-bundle.jsx` é transpilado no navegador pelo Babel standalone — ótimo para prototipagem e para colar num app existente, pesado demais como dependência de produção em escala. Para produção, migre o conteúdo dos componentes para o pipeline de build do seu projeto (ver acima).
- `assets/logo.png` (220×115 px) não foi incluído — é baixa resolução demais para a maioria dos usos; peça o arquivo em alta resolução ao time de marca antes de embutir a marca em outro app.
- Este pacote reflete o sistema no momento da exportação. Gere um novo pacote a partir do projeto sempre que o sistema mudar — não há sincronização automática.
