const LOGO_URLS = Object.fromEntries(
  Object.entries(
    import.meta.glob('../../assets/providers/*.svg', { eager: true, query: '?url', import: 'default' }),
  ).map(([path, url]) => [path.split('/').pop().replace('.svg', ''), url]),
);

export default function ProviderLogo({ provider }) {
  const url = provider.logo_url || LOGO_URLS[provider.slug];
  if (!url)
    return (
      <span className="provider-logo provider-logo-fallback" aria-hidden="true">
        {provider.name[0]}
      </span>
    );
  return (
    <span className="provider-logo">
      <img src={url} alt="" />
    </span>
  );
}
