import React from 'react';
import { motion } from 'framer-motion';
import './GlassCard.css';

/**
 * GlassCard – reusable glass‑morphic container with subtle elevation and animation.
 * Props:
 *   children – content to render inside the card.
 *   className – optional additional class names.
 *   style – optional inline style overrides.
 */
const GlassCard = ({ children, className = '', style = {} }) => {
  return (
    <motion.div
      className={`glass-card ${className}`}
      style={style}
      initial={{ opacity: 0, y: 20 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.4, ease: 'easeOut' }}
    >
      {children}
    </motion.div>
  );
};

export default GlassCard;
