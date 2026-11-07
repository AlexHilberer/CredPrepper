import { useState } from 'react';
import { api } from '../../shared/lib/api.js';
import Dialog from '../../shared/ui/Dialog.jsx';
import { Field, FieldError } from '../../shared/ui/FormBits.jsx';

export default function NewProviderDialog({ onClose, onCreated }) {
  const [name, setName] = useState('');
  const [websiteUrl, setWebsiteUrl] = useState('');
  const [logo, setLogo] = useState(null);
  const [errors, setErrors] = useState({});
  const [isSaving, setIsSaving] = useState(false);

  async function handleSubmit(event) {
    event.preventDefault();
    const form = new FormData();
    form.append('name', name);
    form.append('website_url', websiteUrl);
    if (logo) form.append('logo', logo);
    setIsSaving(true);
    try {
      onCreated(await api.createProvider(form));
    } catch (saveError) {
      setErrors(saveError.fields ?? { form: saveError.message });
      setIsSaving(false);
    }
  }

  return (
    <Dialog title="New provider" onClose={onClose} isBusy={isSaving}>
      <form className="dialog-form" onSubmit={handleSubmit} noValidate>
        <div className="dialog-body">
          <Field label="Name" error={errors.name} isRequired>
            {control => (
              <input
                {...control}
                className="editor-input"
                value={name}
                onChange={event => setName(event.target.value)}
                placeholder="HashiCorp"
                autoFocus
              />
            )}
          </Field>
          <Field label="Website" error={errors.website_url}>
            {control => (
              <input
                {...control}
                className="editor-input"
                value={websiteUrl}
                onChange={event => setWebsiteUrl(event.target.value)}
                placeholder="https://www.hashicorp.com"
              />
            )}
          </Field>
          <Field label="Logo" hint="PNG, JPEG, GIF or WebP, up to 5 MB." error={errors.logo}>
            {control => (
              <input
                {...control}
                type="file"
                accept="image/png,image/jpeg,image/gif,image/webp"
                onChange={event => setLogo(event.target.files[0] ?? null)}
              />
            )}
          </Field>
          <FieldError message={errors.form} />
        </div>
        <footer className="dialog-footer dialog-footer-end">
          <button type="button" className="button button-text" onClick={onClose} disabled={isSaving}>
            Cancel
          </button>
          <button type="submit" className="button button-primary" disabled={isSaving}>
            {isSaving ? 'Creating…' : 'Create provider'}
          </button>
        </footer>
      </form>
    </Dialog>
  );
}
