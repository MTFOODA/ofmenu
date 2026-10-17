/**
 * src/main.jsx — React entry point.
 * Provider order matters:
 *   Auth (session) → Preferences (per-user language/theme) → I18n (uses language).
 * The legacy CSS design system is imported once (single source of truth).
 */
import React from 'react';
import { createRoot } from 'react-dom/client';
import { BrowserRouter } from 'react-router-dom';
import './styles/imports.js';
import { AuthProvider } from './context/AuthContext.jsx';
import { PreferencesProvider } from './context/PreferencesContext.jsx';
import { I18nProvider } from './context/I18nContext.jsx';
import { ToastProvider } from './context/ToastContext.jsx';
import { CustomerProvider } from './context/CustomerContext.jsx';
import App from './App.jsx';

createRoot(document.getElementById('root')).render(
  <React.StrictMode>
    <BrowserRouter>
      <AuthProvider>
        <PreferencesProvider>
          <I18nProvider>
            <ToastProvider>
              <CustomerProvider>
                <App />
              </CustomerProvider>
            </ToastProvider>
          </I18nProvider>
        </PreferencesProvider>
      </AuthProvider>
    </BrowserRouter>
  </React.StrictMode>
);
