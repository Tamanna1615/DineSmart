import React from 'react';
import './PrimaryButton.css';

/**
 * PrimaryButton – gradient button with hover and disabled states.
 * Props:
 *   children – button label/content.
 *   onClick – click handler.
 *   disabled – boolean to disable.
 *   className – optional extra classes.
 */
const PrimaryButton = ({ children, onClick, disabled = false, className = '' }) => (
  <button
    className={`primary-button ${className}`}
    onClick={onClick}
    disabled={disabled}
  >
    {children}
  </button>
);

export default PrimaryButton;
