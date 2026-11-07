import React from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import App from './app/App.jsx';
import { AuthProvider } from './shared/session/auth.jsx';
import { NotifyProvider } from './shared/session/notify.jsx';
import './styles/base.css';
import './styles/question.css';
import './styles/home.css';
import './styles/exam.css';
import './styles/editor.css';
import './styles/admin.css';
import './styles/export.css';
import './styles/import.css';
import './styles/examMode.css';
import './styles/menu.css';
import './styles/banner.css';
import './styles/helper.css';
import './styles/mobile.css';
import './styles/light.css';

createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <BrowserRouter>
      <AuthProvider>
        <NotifyProvider>
          <App />
        </NotifyProvider>
      </AuthProvider>
    </BrowserRouter>
  </React.StrictMode>,
);
