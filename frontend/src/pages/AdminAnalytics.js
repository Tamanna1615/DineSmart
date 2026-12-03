import React, { useState, useEffect, useCallback } from 'react';
import axios from 'axios';
import { FaChartLine, FaCalendarAlt, FaUsers, FaUtensils, FaSync, FaDownload, FaCode, FaCheck, FaExclamationCircle, FaChartBar, FaChartArea, FaCircle, FaChartPie } from 'react-icons/fa';

axios.defaults.withCredentials = true;

function AdminAnalytics() {
    const [analytics, setAnalytics] = useState(null);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState(null);
    const [selectedDate, setSelectedDate] = useState('');
    const [activeChartTab, setActiveChartTab] = useState('sales'); // 'sales', 'customer', 'dishes'
    const [showPostmanModal, setShowPostmanModal] = useState(false);
    const [copiedCurl, setCopiedCurl] = useState(false);
    
    // Chart type states
    const [salesChartType, setSalesChartType] = useState('bar');
    const [customerChartType, setCustomerChartType] = useState('bar');
    const [dishesChartType, setDishesChartType] = useState('bar');

    // Fetch analytics data from backend
    const fetchAnalytics = useCallback(async (dateFilter = '', salesType = 'bar', customerType = 'bar', dishesType = 'bar') => {
        setLoading(true);
        setError(null);
        try {
            const params = {
                sales_chart_type: salesType,
                customer_chart_type: customerType,
                dishes_chart_type: dishesType
            };
            if (dateFilter) {
                params.date = dateFilter;
            }
            const res = await axios.get('/api/admin/analytics', { params });
            setAnalytics(res.data);
        } catch (err) {
            console.error('Failed to fetch analytics:', err);
            setError(err.response?.data?.message || err.message || 'Failed to load analytics data.');
        } finally {
            setLoading(false);
        }
    }, []);

    useEffect(() => {
        fetchAnalytics(selectedDate, salesChartType, customerChartType, dishesChartType);
    }, [fetchAnalytics, selectedDate, salesChartType, customerChartType, dishesChartType]);

    const handleDateChange = (e) => {
        const val = e.target.value;
        setSelectedDate(val);
    };

    const handleClearDate = () => {
        setSelectedDate('');
    };

    const handleDownloadChart = (chartBase64, filename) => {
        if (!chartBase64) return;
        const link = document.createElement('a');
        link.href = chartBase64;
        link.download = filename;
        document.body.appendChild(link);
        link.click();
        document.body.removeChild(link);
    };

    const postmanCurlCommand = `curl -X GET "http://localhost:5000/api/admin/analytics${selectedDate ? `?date=${selectedDate}` : ''}" \\
  -H "X-Admin-Key: admin123"`;

    const handleCopyCurl = () => {
        navigator.clipboard.writeText(postmanCurlCommand);
        setCopiedCurl(true);
        setTimeout(() => setCopiedCurl(false), 2500);
    };

    const kpis = analytics?.kpis || {};
    const charts = analytics?.charts || {};
    const topDishes = analytics?.top_dishes || [];
    const dailyTrends = analytics?.daily_trends || [];

    return (
        <div className="admin-analytics-container page-content">
            {/* --- TOP HEADER & CONTROLS --- */}
            <div className="analytics-header">
                <div>
                    <div className="analytics-badge">
                        <span className="live-dot"></span> Real-time Intelligence Engine
                    </div>
                    <h2 className="analytics-title">
                        📊 Executive Data Analytics & Insights
                    </h2>
                    <p className="analytics-subtitle">
                        Comprehensive sales trajectories, customer dynamics, and Matplotlib data visualizations.
                    </p>
                </div>

                <div className="analytics-controls">
                    {/* Date filter for Particular Day analysis */}
                    <div className="date-picker-box">
                        <label htmlFor="target-date-input" className="date-label">
                            <FaCalendarAlt /> Particular Day Analysis:
                        </label>
                        <div className="date-input-group">
                            <input
                                id="target-date-input"
                                type="date"
                                className="form-control date-input"
                                value={selectedDate}
                                onChange={handleDateChange}
                                title="Select a particular date to analyze hourly sales velocity"
                            />
                            {selectedDate && (
                                <button
                                    onClick={handleClearDate}
                                    className="btn-clear-date"
                                    title="Show all-time / trend view"
                                >
                                    ✕ All
                                </button>
                            )}
                        </div>
                    </div>

                    {/* Refresh & API Buttons */}
                    <div className="action-buttons">
                        <button
                            onClick={() => fetchAnalytics(selectedDate)}
                            className="btn-refresh"
                            disabled={loading}
                            title="Refresh real-time analytics"
                        >
                            <FaSync className={loading ? 'spin' : ''} /> Refresh
                        </button>
                        <button
                            onClick={() => setShowPostmanModal(true)}
                            className="btn-postman"
                            title="View Postman API specs and cURL"
                        >
                            <FaCode /> Postman / API
                        </button>
                    </div>
                </div>
            </div>

            {/* Error banner */}
            {error && (
                <div className="analytics-error-banner">
                    <FaExclamationCircle />
                    <span>{error}</span>
                </div>
            )}

            {/* --- KPI STAT CARDS --- */}
            <div className="kpi-grid">
                {/* Total Revenue */}
                <div className="kpi-card revenue-card">
                    <div className="kpi-icon-wrap cyan-glow">
                        ₹
                    </div>
                    <div className="kpi-content">
                        <span className="kpi-label">Total Revenue</span>
                        <h3 className="kpi-value">₹{Number(kpis.total_revenue || 0).toLocaleString()}</h3>
                        <div className="kpi-meta">
                            <span>Orders: ₹{Number(kpis.order_revenue || 0).toLocaleString()}</span>
                            <span>•</span>
                            <span>Bookings: ₹{Number(kpis.booking_revenue || 0).toLocaleString()}</span>
                        </div>
                    </div>
                </div>

                {/* Total Bookings */}
                <div className="kpi-card bookings-card">
                    <div className="kpi-icon-wrap purple-glow">
                        <FaCalendarAlt />
                    </div>
                    <div className="kpi-content">
                        <span className="kpi-label">Table Reservations</span>
                        <h3 className="kpi-value">{kpis.total_bookings || 0}</h3>
                        <div className="kpi-meta">
                            <span className="badge-confirmed">{kpis.confirmed_bookings || 0} Confirmed</span>
                            <span>•</span>
                            <span className="badge-cancelled">{kpis.cancelled_bookings || 0} Cancelled</span>
                        </div>
                    </div>
                </div>

                {/* Active Diners & Customers */}
                <div className="kpi-card customers-card">
                    <div className="kpi-icon-wrap orange-glow">
                        <FaUsers />
                    </div>
                    <div className="kpi-content">
                        <span className="kpi-label">Registered Customers</span>
                        <h3 className="kpi-value">{kpis.total_customers || 0}</h3>
                        <div className="kpi-meta">
                            <span>Total Users: {kpis.total_users || 0}</span>
                            <span>•</span>
                            <span className="text-highlight">Verified Diners</span>
                        </div>
                    </div>
                </div>

                {/* Average Order Value */}
                <div className="kpi-card aov-card">
                    <div className="kpi-icon-wrap green-glow">
                        <FaChartLine />
                    </div>
                    <div className="kpi-content">
                        <span className="kpi-label">Average Order Value</span>
                        <h3 className="kpi-value">₹{Number(kpis.average_order_value || 0).toFixed(0)}</h3>
                        <div className="kpi-meta">
                            <span>Total Orders: {kpis.total_orders || 0}</span>
                            <span>•</span>
                            <span>Per Transaction</span>
                        </div>
                    </div>
                </div>
            </div>

            {/* --- VISUAL ANALYTICS & MATPLOTLIB GRAPHS --- */}
            <div className="analytics-section">
                <div className="section-header">
                    <div className="chart-tabs">
                        <button
                            className={`chart-tab ${activeChartTab === 'sales' ? 'active' : ''}`}
                            onClick={() => setActiveChartTab('sales')}
                        >
                            📈 {selectedDate ? `Particular Day Sales & Tables (${selectedDate})` : 'Sales & Revenue Trend'}
                        </button>
                        <button
                            className={`chart-tab ${activeChartTab === 'customer' ? 'active' : ''}`}
                            onClick={() => setActiveChartTab('customer')}
                        >
                            👥 Customer Dynamics & Bookings
                        </button>
                        <button
                            className={`chart-tab ${activeChartTab === 'dishes' ? 'active' : ''}`}
                            onClick={() => setActiveChartTab('dishes')}
                        >
                            🍽️ Most-Ordered Dishes Matrix
                        </button>
                    </div>

                    <div className="chart-actions">
                        {/* Chart Type Switcher */}
                        <div className="chart-type-switcher">
                            {activeChartTab === 'sales' && (
                                <>
                                    <button 
                                        className={`chart-type-btn ${salesChartType === 'bar' ? 'active' : ''}`}
                                        onClick={() => setSalesChartType('bar')}
                                        title="Bar Chart"
                                    >
                                        <FaChartBar />
                                    </button>
                                    <button 
                                        className={`chart-type-btn ${salesChartType === 'line' ? 'active' : ''}`}
                                        onClick={() => setSalesChartType('line')}
                                        title="Line Chart"
                                    >
                                        <FaChartLine />
                                    </button>
                                    <button 
                                        className={`chart-type-btn ${salesChartType === 'area' ? 'active' : ''}`}
                                        onClick={() => setSalesChartType('area')}
                                        title="Area Chart"
                                    >
                                        <FaChartArea />
                                    </button>
                                    <button 
                                        className={`chart-type-btn ${salesChartType === 'scatter' ? 'active' : ''}`}
                                        onClick={() => setSalesChartType('scatter')}
                                        title="Scatter Plot"
                                    >
                                        <FaCircle />
                                    </button>
                                    <button 
                                        className={`chart-type-btn ${salesChartType === 'pie' ? 'active' : ''}`}
                                        onClick={() => setSalesChartType('pie')}
                                        title="Pie Chart"
                                    >
                                        <FaChartPie />
                                    </button>
                                    <button 
                                        className={`chart-type-btn ${salesChartType === 'donut' ? 'active' : ''}`}
                                        onClick={() => setSalesChartType('donut')}
                                        title="Donut Chart"
                                    >
                                        🍩
                                    </button>
                                </>
                            )}
                            {activeChartTab === 'customer' && (
                                <>
                                    <button 
                                        className={`chart-type-btn ${customerChartType === 'bar' ? 'active' : ''}`}
                                        onClick={() => setCustomerChartType('bar')}
                                        title="Bar Chart"
                                    >
                                        <FaChartBar />
                                    </button>
                                    <button 
                                        className={`chart-type-btn ${customerChartType === 'line' ? 'active' : ''}`}
                                        onClick={() => setCustomerChartType('line')}
                                        title="Line Chart"
                                    >
                                        <FaChartLine />
                                    </button>
                                    <button 
                                        className={`chart-type-btn ${customerChartType === 'area' ? 'active' : ''}`}
                                        onClick={() => setCustomerChartType('area')}
                                        title="Area Chart"
                                    >
                                        <FaChartArea />
                                    </button>
                                    <button 
                                        className={`chart-type-btn ${customerChartType === 'scatter' ? 'active' : ''}`}
                                        onClick={() => setCustomerChartType('scatter')}
                                        title="Scatter Plot"
                                    >
                                        <FaCircle />
                                    </button>
                                    <button 
                                        className={`chart-type-btn ${customerChartType === 'pie' ? 'active' : ''}`}
                                        onClick={() => setCustomerChartType('pie')}
                                        title="Pie Chart"
                                    >
                                        <FaChartPie />
                                    </button>
                                    <button 
                                        className={`chart-type-btn ${customerChartType === 'donut' ? 'active' : ''}`}
                                        onClick={() => setCustomerChartType('donut')}
                                        title="Donut Chart"
                                    >
                                        🍩
                                    </button>
                                </>
                            )}
                            {activeChartTab === 'dishes' && (
                                <>
                                    <button 
                                        className={`chart-type-btn ${dishesChartType === 'bar' ? 'active' : ''}`}
                                        onClick={() => setDishesChartType('bar')}
                                        title="Bar Chart"
                                    >
                                        <FaChartBar />
                                    </button>
                                    <button 
                                        className={`chart-type-btn ${dishesChartType === 'line' ? 'active' : ''}`}
                                        onClick={() => setDishesChartType('line')}
                                        title="Line Chart"
                                    >
                                        <FaChartLine />
                                    </button>
                                    <button 
                                        className={`chart-type-btn ${dishesChartType === 'area' ? 'active' : ''}`}
                                        onClick={() => setDishesChartType('area')}
                                        title="Area Chart"
                                    >
                                        <FaChartArea />
                                    </button>
                                    <button 
                                        className={`chart-type-btn ${dishesChartType === 'scatter' ? 'active' : ''}`}
                                        onClick={() => setDishesChartType('scatter')}
                                        title="Scatter Plot"
                                    >
                                        <FaCircle />
                                    </button>
                                    <button 
                                        className={`chart-type-btn ${dishesChartType === 'pie' ? 'active' : ''}`}
                                        onClick={() => setDishesChartType('pie')}
                                        title="Pie Chart"
                                    >
                                        <FaChartPie />
                                    </button>
                                    <button 
                                        className={`chart-type-btn ${dishesChartType === 'donut' ? 'active' : ''}`}
                                        onClick={() => setDishesChartType('donut')}
                                        title="Donut Chart"
                                    >
                                        🍩
                                    </button>
                                </>
                            )}
                        </div>

                        {/* Download button */}
                        {activeChartTab === 'sales' && charts.sales_chart_base64 && (
                            <button
                                onClick={() => handleDownloadChart(charts.sales_chart_base64, `sales-analysis-${selectedDate || 'trend'}.png`)}
                                className="btn-chart-action"
                            >
                                <FaDownload /> Export
                            </button>
                        )}
                        {activeChartTab === 'customer' && charts.customer_chart_base64 && (
                            <button
                                onClick={() => handleDownloadChart(charts.customer_chart_base64, 'customer-growth-analysis.png')}
                                className="btn-chart-action"
                            >
                                <FaDownload /> Export
                            </button>
                        )}
                        {activeChartTab === 'dishes' && charts.dish_popularity_chart_base64 && (
                            <button
                                onClick={() => handleDownloadChart(charts.dish_popularity_chart_base64, 'top-dishes-matrix.png')}
                                className="btn-chart-action"
                            >
                                <FaDownload /> Export
                            </button>
                        )}
                    </div>
                </div>

                <div className="chart-display-container">
                    {loading ? (
                        <div className="chart-loading-placeholder">
                            <div className="loader-ring"></div>
                            <p>Rendering high-resolution Matplotlib data visualization...</p>
                        </div>
                    ) : (
                        <>
                            {activeChartTab === 'sales' && (
                                <div className="chart-view">
                                    <div className="chart-badge-info">
                                        {selectedDate ? (
                                            <span>Showing hourly breakdown of food orders, table reservations, and activity for <strong>{selectedDate}</strong></span>
                                        ) : (
                                            <span>Showing timeline trend across recorded reservation dates & order timestamps</span>
                                        )}
                                    </div>
                                    {charts.sales_chart_base64 ? (
                                        <img
                                            src={charts.sales_chart_base64}
                                            alt="Sales analysis chart generated by Matplotlib"
                                            className="matplotlib-chart-img"
                                        />
                                    ) : (
                                        <div className="no-chart-msg">No sales graph data available.</div>
                                    )}
                                </div>
                            )}

                            {activeChartTab === 'customer' && (
                                <div className="chart-view">
                                    <div className="chart-badge-info">
                                        <span>Customer account creation trajectory correlated with dining reservation volume</span>
                                    </div>
                                    {charts.customer_chart_base64 ? (
                                        <img
                                            src={charts.customer_chart_base64}
                                            alt="Customer analysis chart generated by Matplotlib"
                                            className="matplotlib-chart-img"
                                        />
                                    ) : (
                                        <div className="no-chart-msg">No customer dynamics data available.</div>
                                    )}
                                </div>
                            )}

                            {activeChartTab === 'dishes' && (
                                <div className="chart-view">
                                    <div className="chart-badge-info">
                                        <span>Ranking of best-selling culinary creations by volume and revenue generation</span>
                                    </div>
                                    {charts.dish_popularity_chart_base64 ? (
                                        <img
                                            src={charts.dish_popularity_chart_base64}
                                            alt="Dish popularity chart generated by Matplotlib"
                                            className="matplotlib-chart-img"
                                        />
                                    ) : (
                                        <div className="no-chart-msg">No dish popularity data available.</div>
                                    )}
                                </div>
                            )}
                        </>
                    )}
                </div>
            </div>

            {/* --- DEEP DIVE DATA TABLES --- */}
            <div className="analytics-tables-grid">
                {/* Top Dishes Table */}
                <div className="glass-panel table-panel">
                    <div className="panel-title-bar">
                        <h4><FaUtensils /> Top Most-Ordered Culinary Dishes</h4>
                        <span className="table-count-badge">{topDishes.length} items</span>
                    </div>

                    <div className="table-responsive">
                        <table className="analytics-table">
                            <thead>
                                <tr>
                                    <th>Dish Name</th>
                                    <th>Category</th>
                                    <th>Quantity</th>
                                    <th>Orders</th>
                                    <th>Total Revenue</th>
                                </tr>
                            </thead>
                            <tbody>
                                {topDishes.length === 0 ? (
                                    <tr>
                                        <td colSpan="5" className="empty-cell">No order items recorded yet.</td>
                                    </tr>
                                ) : (
                                    topDishes.map((dish, idx) => (
                                        <tr key={idx}>
                                            <td className="dish-name-cell">
                                                <span className="rank-indicator">#{idx + 1}</span>
                                                <strong>{dish.name}</strong>
                                            </td>
                                            <td>
                                                <span className="category-pill">{dish.category || 'Main Course'}</span>
                                            </td>
                                            <td className="qty-cell">{dish.quantity} units</td>
                                            <td>{dish.orders_count}</td>
                                            <td className="revenue-cell">₹{Number(dish.revenue || 0).toLocaleString()}</td>
                                        </tr>
                                    ))
                                )}
                            </tbody>
                        </table>
                    </div>
                </div>

                {/* Daily Activity Breakdown */}
                <div className="glass-panel table-panel">
                    <div className="panel-title-bar">
                        <h4><FaChartLine /> Daily Sales & Bookings Breakdown</h4>
                        <span className="table-count-badge">{dailyTrends.length} days recorded</span>
                    </div>

                    <div className="table-responsive">
                        <table className="analytics-table">
                            <thead>
                                <tr>
                                    <th>Date</th>
                                    <th>Orders</th>
                                    <th>Bookings</th>
                                    <th>Order Sales</th>
                                    <th>Total Revenue</th>
                                    <th>Action</th>
                                </tr>
                            </thead>
                            <tbody>
                                {dailyTrends.length === 0 ? (
                                    <tr>
                                        <td colSpan="6" className="empty-cell">No activity history found.</td>
                                    </tr>
                                ) : (
                                    dailyTrends.map((dt, idx) => (
                                        <tr key={idx} className={selectedDate === dt.date ? 'selected-row' : ''}>
                                            <td>
                                                <span className="date-badge">{dt.date}</span>
                                            </td>
                                            <td>{dt.order_count}</td>
                                            <td>{dt.booking_count}</td>
                                            <td>₹{Number(dt.order_revenue || 0).toLocaleString()}</td>
                                            <td className="revenue-cell">₹{Number(dt.total_revenue || 0).toLocaleString()}</td>
                                            <td>
                                                <button
                                                    onClick={() => {
                                                        setSelectedDate(dt.date);
                                                        setActiveChartTab('sales');
                                                    }}
                                                    className="btn-inspect-date"
                                                    title="Inspect this day's hourly graph"
                                                >
                                                    Inspect Day
                                                </button>
                                            </td>
                                        </tr>
                                    ))
                                )}
                            </tbody>
                        </table>
                    </div>
                </div>
            </div>

            {/* --- POSTMAN & API DEVELOPER MODAL --- */}
            {showPostmanModal && (
                <div className="postman-modal-overlay" onClick={() => setShowPostmanModal(false)}>
                    <div className="postman-modal-card" onClick={(e) => e.stopPropagation()}>
                        <div className="modal-header">
                            <h3>🚀 Postman & REST API Endpoint Reference</h3>
                            <button className="btn-close-modal" onClick={() => setShowPostmanModal(false)}>&times;</button>
                        </div>
                        <div className="modal-body">
                            <p className="modal-desc">
                                Admins and external tools can consume the analytics API directly via Postman, curl, or frontend clients using either an authenticated session or the <code>X-Admin-Key</code> / Bearer header.
                            </p>

                            <div className="api-endpoint-box">
                                <span className="http-method get">GET</span>
                                <span className="endpoint-url">/api/admin/analytics</span>
                            </div>

                            <h5 style={{ color: 'var(--neon-cyan)', marginTop: '1.2rem', marginBottom: '0.5rem' }}>cURL Command for Postman / Terminal:</h5>
                            <div className="code-snippet-box">
                                <pre>{postmanCurlCommand}</pre>
                                <button className="btn-copy-curl" onClick={handleCopyCurl}>
                                    {copiedCurl ? <><FaCheck /> Copied!</> : 'Copy cURL'}
                                </button>
                            </div>

                            <h5 style={{ color: 'var(--neon-cyan)', marginTop: '1.2rem', marginBottom: '0.5rem' }}>Direct Matplotlib Chart Image URLs:</h5>
                            <ul className="image-urls-list">
                                <li>
                                    <span className="http-method get mini">GET</span>
                                    <code>/api/admin/analytics/charts/sales.png?date={selectedDate || 'YYYY-MM-DD'}</code>
                                    <span className="url-desc">(Returns PNG of particular day hourly velocity)</span>
                                </li>
                                <li>
                                    <span className="http-method get mini">GET</span>
                                    <code>/api/admin/analytics/charts/customer.png</code>
                                    <span className="url-desc">(Returns PNG of customer growth curve)</span>
                                </li>
                                <li>
                                    <span className="http-method get mini">GET</span>
                                    <code>/api/admin/analytics/charts/dishes.png</code>
                                    <span className="url-desc">(Returns PNG of top dishes horizontal bar chart)</span>
                                </li>
                            </ul>
                        </div>
                        <div className="modal-footer">
                            <button className="btn btn-primary" onClick={() => setShowPostmanModal(false)}>Close</button>
                        </div>
                    </div>
                </div>
            )}

            {/* Component scoped styling */}
            <style jsx>{`
                .admin-analytics-container {
                    max-width: 1400px;
                    margin: 0 auto;
                    padding: 1.5rem 2rem 3rem 2rem;
                }

                .analytics-header {
                    display: flex;
                    justify-content: space-between;
                    align-items: flex-end;
                    margin-bottom: 2rem;
                    flex-wrap: wrap;
                    gap: 1.5rem;
                }

                .analytics-badge {
                    display: inline-flex;
                    align-items: center;
                    gap: 8px;
                    background: rgba(0, 243, 255, 0.1);
                    border: 1px solid rgba(0, 243, 255, 0.3);
                    color: var(--neon-cyan, #00f3ff);
                    padding: 0.3rem 0.8rem;
                    border-radius: 50px;
                    font-size: 0.8rem;
                    font-weight: 600;
                    margin-bottom: 0.5rem;
                }

                .live-dot {
                    width: 8px;
                    height: 8px;
                    background: #39ff14;
                    border-radius: 50%;
                    box-shadow: 0 0 10px #39ff14;
                    animation: pulse 2s infinite;
                }

                .analytics-title {
                    font-family: 'Orbitron', sans-serif;
                    font-size: 1.9rem;
                    margin: 0;
                    background: linear-gradient(135deg, #00f3ff 0%, #b026ff 100%);
                    -webkit-background-clip: text;
                    -webkit-text-fill-color: transparent;
                }

                .analytics-subtitle {
                    color: var(--text-muted, #94a3b8);
                    margin: 0.4rem 0 0 0;
                    font-size: 0.95rem;
                }

                .analytics-controls {
                    display: flex;
                    align-items: flex-end;
                    gap: 1rem;
                    flex-wrap: wrap;
                }

                .date-picker-box {
                    display: flex;
                    flex-direction: column;
                    gap: 0.4rem;
                }

                .date-label {
                    color: var(--text-secondary, #cbd5e1);
                    font-size: 0.8rem;
                    font-weight: 600;
                    display: flex;
                    align-items: center;
                    gap: 6px;
                }

                .date-input-group {
                    display: flex;
                    align-items: center;
                    gap: 6px;
                }

                .date-input {
                    background: rgba(22, 33, 62, 0.8);
                    border: 1px solid rgba(0, 243, 255, 0.3);
                    color: #fff;
                    padding: 0.45rem 0.8rem;
                    border-radius: 8px;
                    font-size: 0.9rem;
                    outline: none;
                }

                .date-input:focus {
                    border-color: #00f3ff;
                    box-shadow: 0 0 10px rgba(0, 243, 255, 0.3);
                }

                .btn-clear-date {
                    background: rgba(255, 59, 127, 0.2);
                    border: 1px solid rgba(255, 59, 127, 0.4);
                    color: #ff3b7f;
                    padding: 0.45rem 0.75rem;
                    border-radius: 8px;
                    cursor: pointer;
                    font-size: 0.8rem;
                    font-weight: 600;
                }

                .action-buttons {
                    display: flex;
                    gap: 0.6rem;
                }

                .btn-refresh, .btn-postman {
                    display: flex;
                    align-items: center;
                    gap: 8px;
                    padding: 0.55rem 1rem;
                    border-radius: 8px;
                    font-weight: 600;
                    font-size: 0.9rem;
                    cursor: pointer;
                    transition: all 0.3s;
                }

                .btn-refresh {
                    background: rgba(0, 243, 255, 0.12);
                    border: 1px solid rgba(0, 243, 255, 0.4);
                    color: #00f3ff;
                }

                .btn-refresh:hover {
                    background: rgba(0, 243, 255, 0.25);
                    box-shadow: 0 0 14px rgba(0, 243, 255, 0.3);
                }

                .btn-postman {
                    background: rgba(176, 38, 255, 0.15);
                    border: 1px solid rgba(176, 38, 255, 0.4);
                    color: #d8b4fe;
                }

                .btn-postman:hover {
                    background: rgba(176, 38, 255, 0.3);
                    box-shadow: 0 0 14px rgba(176, 38, 255, 0.3);
                }

                .spin {
                    animation: spin 1s linear infinite;
                }

                @keyframes spin {
                    100% { transform: rotate(360deg); }
                }

                @keyframes pulse {
                    0% { opacity: 0.5; }
                    50% { opacity: 1; }
                    100% { opacity: 0.5; }
                }

                .analytics-error-banner {
                    display: flex;
                    align-items: center;
                    gap: 12px;
                    padding: 1rem 1.5rem;
                    background: rgba(239, 68, 68, 0.15);
                    border: 1px solid rgba(239, 68, 68, 0.4);
                    border-radius: 12px;
                    color: #fca5a5;
                    margin-bottom: 1.5rem;
                }

                /* KPI Grid */
                .kpi-grid {
                    display: grid;
                    grid-template-columns: repeat(auto-fit, minmax(260px, 1fr));
                    gap: 1.25rem;
                    margin-bottom: 2rem;
                }

                .kpi-card {
                    display: flex;
                    align-items: center;
                    gap: 1.2rem;
                    padding: 1.4rem;
                    border-radius: 16px;
                    background: rgba(19, 28, 49, 0.7);
                    backdrop-filter: blur(12px);
                    border: 1px solid rgba(255, 255, 255, 0.08);
                    box-shadow: 0 10px 30px rgba(0, 0, 0, 0.25);
                    transition: transform 0.3s, border-color 0.3s;
                }

                .kpi-card:hover {
                    transform: translateY(-3px);
                    border-color: rgba(0, 243, 255, 0.3);
                }

                .kpi-icon-wrap {
                    width: 56px;
                    height: 56px;
                    border-radius: 14px;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    font-size: 1.5rem;
                    font-weight: 700;
                    flex-shrink: 0;
                }

                .cyan-glow {
                    background: rgba(0, 243, 255, 0.12);
                    color: #00f3ff;
                    border: 1px solid rgba(0, 243, 255, 0.4);
                    box-shadow: 0 0 15px rgba(0, 243, 255, 0.2);
                }

                .purple-glow {
                    background: rgba(176, 38, 255, 0.12);
                    color: #b026ff;
                    border: 1px solid rgba(176, 38, 255, 0.4);
                    box-shadow: 0 0 15px rgba(176, 38, 255, 0.2);
                }

                .orange-glow {
                    background: rgba(255, 145, 0, 0.12);
                    color: #ff9100;
                    border: 1px solid rgba(255, 145, 0, 0.4);
                    box-shadow: 0 0 15px rgba(255, 145, 0, 0.2);
                }

                .green-glow {
                    background: rgba(57, 255, 20, 0.12);
                    color: #39ff14;
                    border: 1px solid rgba(57, 255, 20, 0.4);
                    box-shadow: 0 0 15px rgba(57, 255, 20, 0.2);
                }

                .kpi-content {
                    flex: 1;
                }

                .kpi-label {
                    display: block;
                    font-size: 0.85rem;
                    color: var(--text-muted, #94a3b8);
                    text-transform: uppercase;
                    letter-spacing: 0.5px;
                    font-weight: 600;
                    margin-bottom: 0.25rem;
                }

                .kpi-value {
                    font-family: 'Orbitron', sans-serif;
                    font-size: 1.6rem;
                    color: #fff;
                    margin: 0 0 0.4rem 0;
                    font-weight: 700;
                }

                .kpi-meta {
                    display: flex;
                    align-items: center;
                    gap: 8px;
                    font-size: 0.78rem;
                    color: #cbd5e1;
                    flex-wrap: wrap;
                }

                .badge-confirmed {
                    color: #39ff14;
                    font-weight: 600;
                }

                .badge-cancelled {
                    color: #ff3b7f;
                    font-weight: 600;
                }

                .text-highlight {
                    color: #00f3ff;
                    font-weight: 600;
                }

                /* Visual Analytics Section */
                .analytics-section {
                    background: rgba(19, 28, 49, 0.7);
                    backdrop-filter: blur(12px);
                    border: 1px solid rgba(0, 243, 255, 0.15);
                    border-radius: 20px;
                    padding: 1.75rem;
                    margin-bottom: 2.5rem;
                    box-shadow: 0 12px 40px rgba(0, 0, 0, 0.35);
                }

                .section-header {
                    display: flex;
                    justify-content: space-between;
                    align-items: center;
                    border-bottom: 1px solid rgba(255, 255, 255, 0.08);
                    padding-bottom: 1rem;
                    margin-bottom: 1.5rem;
                    flex-wrap: wrap;
                    gap: 1rem;
                }

                .chart-tabs {
                    display: flex;
                    gap: 0.5rem;
                    flex-wrap: wrap;
                }

                .chart-tab {
                    background: rgba(255, 255, 255, 0.04);
                    border: 1px solid rgba(255, 255, 255, 0.1);
                    color: var(--text-muted, #94a3b8);
                    padding: 0.55rem 1.1rem;
                    border-radius: 10px;
                    cursor: pointer;
                    font-weight: 600;
                    font-size: 0.88rem;
                    transition: all 0.25s;
                }

                .chart-tab:hover {
                    background: rgba(0, 243, 255, 0.08);
                    color: #fff;
                }

                .chart-tab.active {
                    background: linear-gradient(135deg, rgba(0, 243, 255, 0.2), rgba(176, 38, 255, 0.2));
                    border-color: #00f3ff;
                    color: #00f3ff;
                    box-shadow: 0 0 12px rgba(0, 243, 255, 0.25);
                }

                .chart-actions {
                    display: flex;
                    gap: 0.5rem;
                }

                .btn-chart-action {
                    display: flex;
                    align-items: center;
                    gap: 6px;
                    background: rgba(255, 255, 255, 0.06);
                    border: 1px solid rgba(255, 255, 255, 0.15);
                    color: #e2e8f0;
                    padding: 0.45rem 0.9rem;
                    border-radius: 8px;
                    font-size: 0.85rem;
                    cursor: pointer;
                    transition: all 0.2s;
                }

                .btn-chart-action:hover {
                    background: rgba(255, 255, 255, 0.15);
                    color: #fff;
                }

                /* Chart Type Switcher */
                .chart-type-switcher {
                    display: flex;
                    gap: 0.35rem;
                    background: rgba(255, 255, 255, 0.04);
                    padding: 0.3rem;
                    border-radius: 10px;
                    border: 1px solid rgba(255, 255, 255, 0.1);
                }

                .chart-type-btn {
                    width: 34px;
                    height: 34px;
                    border-radius: 8px;
                    background: rgba(255, 255, 255, 0.04);
                    border: 1px solid rgba(255, 255, 255, 0.1);
                    color: rgba(255, 255, 255, 0.6);
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    cursor: pointer;
                    transition: all 0.2s ease;
                    font-size: 0.85rem;
                }

                .chart-type-btn:hover {
                    background: rgba(0, 243, 255, 0.12);
                    border-color: rgba(0, 243, 255, 0.3);
                    color: #00f3ff;
                    transform: translateY(-1px);
                }

                .chart-type-btn.active {
                    background: linear-gradient(135deg, rgba(0, 243, 255, 0.2), rgba(176, 38, 255, 0.2));
                    border-color: #00f3ff;
                    color: #00f3ff;
                    box-shadow: 0 0 12px rgba(0, 243, 255, 0.25);
                }

                .chart-display-container {
                    min-height: 400px;
                    display: flex;
                    align-items: center;
                    justify-content: center;
                }

                .chart-loading-placeholder {
                    text-align: center;
                    color: var(--text-muted, #94a3b8);
                    padding: 3rem;
                }

                .loader-ring {
                    display: inline-block;
                    width: 44px;
                    height: 44px;
                    border: 4px solid rgba(0, 243, 255, 0.2);
                    border-radius: 50%;
                    border-top-color: #00f3ff;
                    animation: spin 1s ease-in-out infinite;
                    margin-bottom: 1rem;
                }

                .chart-view {
                    width: 100%;
                    text-align: center;
                }

                .chart-badge-info {
                    font-size: 0.85rem;
                    color: var(--text-secondary, #cbd5e1);
                    margin-bottom: 1rem;
                    text-align: left;
                }

                .matplotlib-chart-img {
                    width: 100%;
                    max-height: 520px;
                    object-fit: contain;
                    border-radius: 12px;
                    border: 1px solid rgba(0, 243, 255, 0.2);
                    box-shadow: 0 8px 30px rgba(0, 0, 0, 0.5);
                    background: #0b0f19;
                }

                .no-chart-msg {
                    padding: 3rem;
                    color: var(--text-muted, #94a3b8);
                }

                /* Tables Grid */
                .analytics-tables-grid {
                    display: grid;
                    grid-template-columns: repeat(auto-fit, minmax(500px, 1fr));
                    gap: 1.5rem;
                }

                .table-panel {
                    padding: 1.5rem;
                    border-radius: 18px;
                }

                .panel-title-bar {
                    display: flex;
                    justify-content: space-between;
                    align-items: center;
                    margin-bottom: 1.2rem;
                }

                .panel-title-bar h4 {
                    font-family: 'Orbitron', sans-serif;
                    color: var(--neon-cyan, #00f3ff);
                    font-size: 1.1rem;
                    margin: 0;
                    display: flex;
                    align-items: center;
                    gap: 8px;
                }

                .table-count-badge {
                    font-size: 0.8rem;
                    color: var(--text-muted, #94a3b8);
                    background: rgba(255, 255, 255, 0.06);
                    padding: 0.2rem 0.6rem;
                    border-radius: 50px;
                }

                .table-responsive {
                    overflow-x: auto;
                }

                .analytics-table {
                    width: 100%;
                    border-collapse: collapse;
                    font-size: 0.9rem;
                }

                .analytics-table th {
                    text-align: left;
                    padding: 0.75rem 1rem;
                    color: var(--text-muted, #94a3b8);
                    border-bottom: 1px solid rgba(255, 255, 255, 0.1);
                    font-weight: 600;
                    font-size: 0.8rem;
                    text-transform: uppercase;
                }

                .analytics-table td {
                    padding: 0.85rem 1rem;
                    border-bottom: 1px solid rgba(255, 255, 255, 0.05);
                    color: var(--text-primary, #f1f5f9);
                }

                .analytics-table tr:hover td {
                    background: rgba(255, 255, 255, 0.03);
                }

                .selected-row td {
                    background: rgba(0, 243, 255, 0.08) !important;
                }

                .dish-name-cell {
                    display: flex;
                    align-items: center;
                    gap: 8px;
                }

                .rank-indicator {
                    color: var(--neon-cyan, #00f3ff);
                    font-weight: 700;
                    font-size: 0.8rem;
                }

                .category-pill {
                    background: rgba(176, 38, 255, 0.15);
                    border: 1px solid rgba(176, 38, 255, 0.3);
                    color: #d8b4fe;
                    padding: 0.2rem 0.6rem;
                    border-radius: 50px;
                    font-size: 0.75rem;
                }

                .qty-cell {
                    font-weight: 600;
                    color: #38bdf8;
                }

                .revenue-cell {
                    font-family: 'Orbitron', sans-serif;
                    color: #39ff14;
                    font-weight: 700;
                }

                .date-badge {
                    font-family: monospace;
                    background: rgba(255, 255, 255, 0.06);
                    padding: 0.2rem 0.5rem;
                    border-radius: 6px;
                }

                .btn-inspect-date {
                    background: rgba(0, 243, 255, 0.1);
                    border: 1px solid rgba(0, 243, 255, 0.3);
                    color: #00f3ff;
                    padding: 0.3rem 0.7rem;
                    border-radius: 6px;
                    cursor: pointer;
                    font-size: 0.75rem;
                    font-weight: 600;
                    transition: all 0.2s;
                }

                .btn-inspect-date:hover {
                    background: #00f3ff;
                    color: #000;
                }

                .empty-cell {
                    text-align: center;
                    color: var(--text-muted, #94a3b8);
                    padding: 2rem !important;
                }

                /* Postman Modal */
                .postman-modal-overlay {
                    position: fixed;
                    top: 0;
                    left: 0;
                    right: 0;
                    bottom: 0;
                    background: rgba(0, 0, 0, 0.75);
                    backdrop-filter: blur(8px);
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    z-index: 2000;
                    padding: 1rem;
                }

                .postman-modal-card {
                    background: #131c31;
                    border: 1px solid rgba(0, 243, 255, 0.3);
                    border-radius: 20px;
                    max-width: 650px;
                    width: 100%;
                    box-shadow: 0 20px 60px rgba(0, 0, 0, 0.6);
                    overflow: hidden;
                    animation: scaleUp 0.25s ease-out;
                }

                @keyframes scaleUp {
                    from { transform: scale(0.95); opacity: 0; }
                    to { transform: scale(1); opacity: 1; }
                }

                .modal-header {
                    display: flex;
                    justify-content: space-between;
                    align-items: center;
                    padding: 1.25rem 1.75rem;
                    border-bottom: 1px solid rgba(255, 255, 255, 0.1);
                }

                .modal-header h3 {
                    margin: 0;
                    font-size: 1.15rem;
                    font-family: 'Orbitron', sans-serif;
                    color: #00f3ff;
                }

                .btn-close-modal {
                    background: none;
                    border: none;
                    color: #94a3b8;
                    font-size: 1.5rem;
                    cursor: pointer;
                }

                .modal-body {
                    padding: 1.5rem 1.75rem;
                    max-height: 70vh;
                    overflow-y: auto;
                }

                .modal-desc {
                    color: #94a3b8;
                    font-size: 0.9rem;
                    line-height: 1.5;
                    margin-bottom: 1rem;
                }

                .api-endpoint-box {
                    display: flex;
                    align-items: center;
                    gap: 10px;
                    background: #0b0f19;
                    padding: 0.75rem 1rem;
                    border-radius: 8px;
                    border: 1px solid rgba(255, 255, 255, 0.1);
                }

                .http-method {
                    background: #3b82f6;
                    color: #fff;
                    padding: 0.2rem 0.5rem;
                    border-radius: 4px;
                    font-size: 0.75rem;
                    font-weight: 700;
                }

                .http-method.mini {
                    font-size: 0.65rem;
                    padding: 0.1rem 0.4rem;
                }

                .endpoint-url {
                    font-family: monospace;
                    color: #38bdf8;
                    font-size: 0.95rem;
                }

                .code-snippet-box {
                    position: relative;
                    background: #080c15;
                    border: 1px solid rgba(0, 243, 255, 0.2);
                    border-radius: 10px;
                    padding: 1rem;
                    overflow-x: auto;
                }

                .code-snippet-box pre {
                    margin: 0;
                    color: #39ff14;
                    font-family: 'Courier New', monospace;
                    font-size: 0.85rem;
                }

                .btn-copy-curl {
                    position: absolute;
                    top: 10px;
                    right: 10px;
                    background: rgba(0, 243, 255, 0.15);
                    border: 1px solid #00f3ff;
                    color: #00f3ff;
                    padding: 0.35rem 0.75rem;
                    border-radius: 6px;
                    cursor: pointer;
                    font-size: 0.78rem;
                    font-weight: 600;
                }

                .image-urls-list {
                    list-style: none;
                    padding: 0;
                    margin: 0;
                    display: flex;
                    flex-direction: column;
                    gap: 0.75rem;
                }

                .image-urls-list li {
                    display: flex;
                    align-items: center;
                    gap: 8px;
                    font-size: 0.85rem;
                    color: #cbd5e1;
                    flex-wrap: wrap;
                }

                .image-urls-list code {
                    font-family: monospace;
                    color: #00f3ff;
                    background: #080c15;
                    padding: 0.2rem 0.5rem;
                    border-radius: 4px;
                }

                .url-desc {
                    color: #94a3b8;
                    font-size: 0.8rem;
                }

                .modal-footer {
                    padding: 1rem 1.75rem;
                    border-top: 1px solid rgba(255, 255, 255, 0.1);
                    text-align: right;
                }

                @media (max-width: 768px) {
                    .analytics-header {
                        flex-direction: column;
                        align-items: flex-start;
                    }
                    .analytics-tables-grid {
                        grid-template-columns: 1fr;
                    }
                }
            `}</style>
        </div>
    );
}

export default AdminAnalytics;
