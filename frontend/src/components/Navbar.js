import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { FaSignOutAlt, FaSignInAlt, FaUserPlus, FaShoppingCart, FaInbox, FaUser, FaUtensils, FaCalendarAlt, FaHistory, FaBars, FaTimes, FaHeart } from 'react-icons/fa';

function Navbar() {
    const { currentUser, logout } = useAuth();
    const navigate = useNavigate();
    const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
    const [diningDropdownOpen, setDiningDropdownOpen] = useState(false);
    const [accountDropdownOpen, setAccountDropdownOpen] = useState(false);

    const handleLogout = async () => {
        try {
            await logout();
            navigate('/');
            setMobileMenuOpen(false);
        } catch (error) {
            console.error("Failed to logout:", error);
        }
    };

    const toggleMobileMenu = () => {
        setMobileMenuOpen(!mobileMenuOpen);
    };

    const closeMobileMenu = () => {
        setMobileMenuOpen(false);
        setDiningDropdownOpen(false);
        setAccountDropdownOpen(false);
    };

    return (
        <>
            <nav className="navbar-premium">
                <div className="navbar-container">
                    {/* Logo */}
                    <Link className="navbar-logo" to="/" onClick={closeMobileMenu}>
                        <svg className="logo-svg" viewBox="0 0 48 48" fill="none" xmlns="http://www.w3.org/2000/svg" width="40" height="40">
                            <defs>
                                <linearGradient id="logoGradient" x1="0%" y1="0%" x2="100%" y2="100%">
                                    <stop offset="0%" stopColor="#00d4ff"/>
                                    <stop offset="50%" stopColor="#7b61ff"/>
                                    <stop offset="100%" stopColor="#b026ff"/>
                                </linearGradient>
                            </defs>
                            
                            {/* Plate circle */}
                            <circle cx="24" cy="24" r="20" stroke="url(#logoGradient)" strokeWidth="2" fill="none"/>
                            
                            {/* Fork */}
                            <path d="M16 14 L16 22 M14 14 L14 20 M18 14 L18 20" stroke="url(#logoGradient)" strokeWidth="1.8" strokeLinecap="round"/>
                            <line x1="16" y1="22" x2="16" y2="30" stroke="url(#logoGradient)" strokeWidth="1.8" strokeLinecap="round"/>
                            
                            {/* Knife */}
                            <line x1="32" y1="14" x2="32" y2="30" stroke="url(#logoGradient)" strokeWidth="2" strokeLinecap="round"/>
                            <path d="M30 14 L34 14 L32 18 Z" fill="url(#logoGradient)"/>
                            
                            {/* AI dot indicator */}
                            <circle cx="24" cy="38" r="2" fill="#00d4ff">
                                <animate attributeName="opacity" values="0.4;1;0.4" dur="2s" repeatCount="indefinite"/>
                            </circle>
                        </svg>
                        <span className="logo-text">FeastMind</span>
                    </Link>

                    {/* Mobile Toggle */}
                    <button className="mobile-toggle" onClick={toggleMobileMenu}>
                        {mobileMenuOpen ? <FaTimes /> : <FaBars />}
                    </button>

                    {/* Nav Links */}
                    <ul className={`navbar-menu ${mobileMenuOpen ? 'active' : ''}`}>

                        {/* Dining Dropdown */}
                        <li className="nav-item dropdown">
                            <button
                                className="nav-link dropdown-toggle"
                                onClick={() => setDiningDropdownOpen(!diningDropdownOpen)}
                            >
                                <FaUtensils /> Dining
                            </button>
                            <ul className={`dropdown-menu ${diningDropdownOpen ? 'show' : ''}`}>
                                <li>
                                    <Link className="dropdown-item" to="/menu" onClick={closeMobileMenu}>
                                        <FaUtensils /> Browse Menu
                                    </Link>
                                </li>
                                <li>
                                    <Link className="dropdown-item" to="/book-table" onClick={closeMobileMenu}>
                                        <FaCalendarAlt /> Book a Table
                                    </Link>
                                </li>
                            </ul>
                        </li>

                        {/* Conditional User Links */}
                        {currentUser ? (
                            <>
                                {/* Cart Link */}
                                <li className="nav-item">
                                    <Link className="nav-link" to="/cart" onClick={closeMobileMenu}>
                                        <FaShoppingCart /> Cart
                                    </Link>
                                </li>

                                {/* My Account Dropdown */}
                                <li className="nav-item dropdown">
                                    <button
                                        className="nav-link dropdown-toggle"
                                        onClick={() => setAccountDropdownOpen(!accountDropdownOpen)}
                                    >
                                        <FaUser /> My Account
                                    </button>
                                    <ul className={`dropdown-menu ${accountDropdownOpen ? 'show' : ''}`}>
                                        <li>
                                            <Link className="dropdown-item" to="/order-history" onClick={closeMobileMenu}>
                                                <FaHistory /> My Orders
                                            </Link>
                                        </li>
                                        <li>
                                            <Link className="dropdown-item" to="/my-reservations" onClick={closeMobileMenu}>
                                                <FaCalendarAlt /> My Reservations
                                            </Link>
                                        </li>
                                        <li>
                                            <Link className="dropdown-item" to="/my-favorites" onClick={closeMobileMenu}>
                                                <FaHeart /> My Favorites
                                            </Link>
                                        </li>
                                        <li>
                                            <Link className="dropdown-item" to="/user-inbox" onClick={closeMobileMenu}>
                                                <FaInbox /> Inbox
                                            </Link>
                                        </li>
                                        <li>
                                            <Link className="dropdown-item" to="/profile" onClick={closeMobileMenu}>
                                                <FaUser /> Profile & Nutrition
                                                <span className="nutrition-labels-hint"> (Calories, Carbs, Protein, Fats)</span>
                                            </Link>
                                        </li>
                                    </ul>
                                </li>

                                {/* Admin Link */}
                                {currentUser.role === 'admin' && (
                                    <>
                                        <li className="nav-item">
                                            <Link className="nav-link admin-link" to="/admin-analytics" onClick={closeMobileMenu}>
                                                📊 Analytics
                                            </Link>
                                        </li>
                                        <li className="nav-item">
                                            <Link className="nav-link admin-link" to="/admin-dashboard" onClick={closeMobileMenu}>
                                                🛡️ Admin
                                            </Link>
                                        </li>
                                    </>
                                )}

                                {/* Logout */}
                                <li className="nav-item">
                                    <button className="nav-link btn-logout" onClick={handleLogout}>
                                        <FaSignOutAlt /> Logout
                                    </button>
                                </li>
                            </>
                        ) : (
                            <>
                                {/* Login/Register */}
                                <li className="nav-item">
                                    <Link className="nav-link" to="/login" onClick={closeMobileMenu}>
                                        <FaSignInAlt /> Login
                                    </Link>
                                </li>
                                <li className="nav-item">
                                    <Link className="nav-link btn-register" to="/signup" onClick={closeMobileMenu}>
                                        <FaUserPlus /> Register
                                    </Link>
                                </li>
                            </>
                        )}
                    </ul>
                </div>
            </nav>

            <style jsx>{`
                .navbar-premium {
                    background: rgba(8, 8, 20, 0.9);
                    backdrop-filter: blur(20px);
                    -webkit-backdrop-filter: blur(20px);
                    padding: 0;
                    box-shadow: 0 1px 0 rgba(255,255,255,0.06), 0 4px 30px rgba(0, 0, 0, 0.4);
                    border-bottom: 1px solid rgba(255, 255, 255, 0.07);
                    position: sticky;
                    top: 0;
                    z-index: 1000;
                }

                .navbar-container {
                    max-width: 1400px;
                    margin: 0 auto;
                    padding: 0 2rem;
                    display: flex;
                    justify-content: space-between;
                    align-items: center;
                    height: 70px;
                }

                .navbar-logo {
                    display: flex;
                    align-items: center;
                    gap: 12px;
                    text-decoration: none;
                    color: #fff;
                    font-size: 1.5rem;
                    font-weight: 700;
                    transition: transform 0.3s;
                }

                .navbar-logo:hover {
                    transform: scale(1.05);
                }

                .logo-svg {
                    flex-shrink: 0;
                    filter: drop-shadow(0 0 8px rgba(0, 212, 255, 0.4));
                }

                .logo-text {
                    background: linear-gradient(135deg, #00d4ff, #b026ff);
                    -webkit-background-clip: text;
                    -webkit-text-fill-color: transparent;
                }

                .mobile-toggle {
                    display: none;
                    background: none;
                    border: none;
                    color: #fff;
                    font-size: 1.5rem;
                    cursor: pointer;
                }

                .navbar-menu {
                    display: flex;
                    list-style: none;
                    margin: 0;
                    padding: 0;
                    gap: 0.5rem;
                    align-items: center;
                }

                .nav-item {
                    position: relative;
                }

                .nav-link, .dropdown-toggle {
                    display: flex;
                    align-items: center;
                    gap: 8px;
                    padding: 10px 18px;
                    color: rgba(255, 255, 255, 0.9);
                    text-decoration: none;
                    border-radius: 8px;
                    transition: all 0.3s;
                    background: none;
                    border: none;
                    cursor: pointer;
                    font-size: 0.95rem;
                    font-weight: 500;
                }

                .nav-link:hover, .dropdown-toggle:hover {
                    background: rgba(255, 255, 255, 0.1);
                    color: #00d4ff;
                }

                .btn-logout {
                    background: rgba(220, 53, 69, 0.2);
                    border: 1px solid rgba(220, 53, 69, 0.5);
                }

                .btn-logout:hover {
                    background: rgba(220, 53, 69, 0.4);
                    color: #fff;
                }

                .btn-register {
                    background: linear-gradient(135deg, #00d4ff, #b026ff);
                    color: #fff;
                    font-weight: 600;
                }

                .btn-register:hover {
                    transform: translateY(-2px);
                    box-shadow: 0 4px 12px rgba(0, 212, 255, 0.4);
                }

                .admin-link {
                    background: rgba(255, 193, 7, 0.2);
                    border: 1px solid rgba(255, 193, 7, 0.5);
                }

                /* Dropdown Styles */
                .dropdown-menu {
                    position: absolute;
                    top: 100%;
                    left: 0;
                    background: rgba(15, 15, 35, 0.98);
                    backdrop-filter: blur(20px);
                    border: 1px solid rgba(0, 212, 255, 0.25);
                    border-radius: 14px;
                    padding: 8px 0;
                    min-width: 220px;
                    list-style: none;
                    margin-top: 8px;
                    opacity: 0;
                    visibility: hidden;
                    transform: translateY(-10px);
                    transition: all 0.25s cubic-bezier(0.4, 0, 0.2, 1);
                    box-shadow: 0 16px 40px rgba(0, 0, 0, 0.5), 0 0 0 1px rgba(0, 212, 255, 0.1);
                }

                .dropdown-menu.show {
                    opacity: 1;
                    visibility: visible;
                    transform: translateY(0);
                }

                .dropdown-item {
                    display: flex;
                    align-items: center;
                    gap: 12px;
                    padding: 12px 20px;
                    color: rgba(255, 255, 255, 0.9);
                    text-decoration: none;
                    transition: all 0.2s;
                    font-size: 0.9rem;
                }

                .dropdown-item:hover {
                    background: rgba(0, 212, 255, 0.1);
                    color: #00d4ff;
                }

                .nutrition-labels-hint {
                    display: block;
                    font-size: 0.75rem;
                    color: rgba(255, 255, 255, 0.5);
                    margin-top: 2px;
                    margin-left: 28px;
                }

                /* Mobile Styles */
                @media (max-width: 992px) {
                    .mobile-toggle {
                        display: block;
                    }

                    .navbar-menu {
                        position: fixed;
                        top: 70px;
                        right: -100%;
                        width: 280px;
                        height: calc(100vh - 70px);
                        background: rgba(10, 10, 25, 0.98);
                        backdrop-filter: blur(20px);
                        flex-direction: column;
                        align-items: flex-start;
                        padding: 2rem;
                        gap: 0;
                        transition: right 0.3s;
                        box-shadow: -4px 0 30px rgba(0, 0, 0, 0.5);
                        overflow-y: auto;
                        border-left: 1px solid rgba(0, 212, 255, 0.15);
                    }

                    .navbar-menu.active {
                        right: 0;
                    }

                    .nav-item {
                        width: 100%;
                        margin: 8px 0;
                    }

                    .nav-link, .dropdown-toggle {
                        width: 100%;
                        justify-content: flex-start;
                        padding: 14px 18px;
                    }

                    .dropdown-menu {
                        position: static;
                        width: 100%;
                        margin-top: 8px;
                        margin-left: 20px;
                        box-shadow: none;
                        border-left: 2px solid #00d4ff;
                        background: rgba(0, 212, 255, 0.05);
                        backdrop-filter: none;
                    }
                }
            `}</style>
        </>
    );
}

export default Navbar;