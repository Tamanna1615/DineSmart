import React, { createContext, useContext, useState, useEffect } from 'react';

// Centralised design‑system tokens (colours, spacing, radii)
const defaultTokens = {
  // Primary palette (premium gradient based)
  primaryStart: '#0e6eb8', // deep blue
  primaryEnd: '#00c9ff',   // bright cyan
  secondary: '#ff6f61',   // warm accent
  // Surface colours
  background: 'var(--bg-dark)',
  surface: 'rgba(255, 255, 255, 0.05)',
  // Shadows / elevation
  elevation1: '0 2px 4px rgba(0,0,0,0.1)',
  elevation2: '0 4px 12px rgba(0,0,0,0.2)',
  // Border radius
  radius: '12px',
  // Typography
  fontFamily: "'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif",
};

const DesignSystemContext = createContext();

export const DesignSystemProvider = ({ children }) => {
  const [tokens] = useState(defaultTokens);
  const [theme, setTheme] = useState(() => localStorage.getItem('theme') || 'dark');

  useEffect(() => {
    document.body.setAttribute('data-theme', theme);
    localStorage.setItem('theme', theme);
  }, [theme]);

  const toggleTheme = () => setTheme(prev => (prev === 'dark' ? 'light' : 'dark'));

  return (
    <DesignSystemContext.Provider value={{ tokens, theme, toggleTheme }}>
      {children}
    </DesignSystemContext.Provider>
  );
};

export const useDesignSystem = () => useContext(DesignSystemContext);
