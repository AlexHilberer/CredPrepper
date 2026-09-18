import { useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../../api.js';
import { Field } from '../../components/editor/FormBits.jsx';

export default function ProviderForm({ onCreated }) {
  const [name, setName] = useState('');
  const [websiteUrl, setWebsiteUrl] = useState('');
  const [logo, setLogo] = useState(null);
  const [errors, setErrors] = useState({});
  const [created, setCreated] = useState(null);
  const [isSaving, setIsSaving] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    const form = new FormData();
    form.append('name', name);
    form.append('website_url', websiteUrl);
    if (logo) form.append('logo', logo);
    setIsSaving(true);
    try {
      setCreated(await api.createProvider(form));
      setErrors({});
      setName('');
      setWebsiteUrl('');
      setLogo(null);
      event.target.reset();
      onCreated();
    } catch (saveError) {
      setErrors(saveError.fields ?? { form: saveError.message });
    } finally {
      setIsSaving(false);
    }
  }

  return (
    <form onSubmit={handleSubmit} noValidate>
      <fieldset className="editor-section">
        <legend>new provider</legend>
        {created && <p className="notice">Created <Link to={`/${created.slug}`}>{created.name}</Link>.</p>}
        <Field label="name" error={errors.name ?? errors.form} isRequired>
          <input className="editor-input" value={name} onChange={event => setName(event.target.value)} aria-label="Provider name" placeholder="HashiCorp" />
        </Field>
        <Field label="website" error={errors.website_url}>
          <input className="editor-input" value={websiteUrl} onChange={event => setWebsiteUrl(event.target.value)} aria-label="Provider website" placeholder="https://www.hashicorp.com" />
        </Field>
        <Field label="logo" hint="PNG, JPEG, GIF or WebP, up to 5 MB." error={errors.logo}>
          <input type="file" accept="image/png,image/jpeg,image/gif,image/webp" onChange={event => setLogo(event.target.files[0] ?? null)} aria-label="Provider logo" />
        </Field>
        <div className="editor-submit">
          <button type="submit" className="button button-primary" disabled={isSaving}>{isSaving ? 'creating…' : 'create provider'}</button>
        </div>
      </fieldset>
    </form>
  );
}
