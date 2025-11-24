import React, { useState, useEffect, useCallback } from 'react';
import axios from 'axios';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from 'recharts';
import { format } from 'date-fns';

// Detect environment and set API URL
const getApiBaseUrl = () => {
  // Check for explicit environment variable first
  if (process.env.REACT_APP_API_URL) {
    return process.env.REACT_APP_API_URL;
  }

  // Check if we're in production (built app)
  if (process.env.NODE_ENV === 'production') {
    // In production, try to detect if we're on S3 and construct API Gateway URL
    // This is a fallback - ideally REACT_APP_API_URL should be set during build
    const hostname = window.location.hostname;
    if (hostname.includes('s3-website') || hostname.includes('s3.')) {
      // Extract region from hostname if possible, default to us-east-1
      const region = 'us-east-1'; // Default region, should be set via env var
      // Note: This is a simplified approach. In practice, set REACT_APP_API_URL during build
      return `https://YOUR_API_ID.execute-api.${region}.amazonaws.com/prod`;
    }
    // If not on S3, assume same origin
    return window.location.origin;
  }

  // Development - use localhost
  return 'http://localhost:8000';
};

const API_BASE_URL = getApiBaseUrl();

function App() {
  const [exchangeRates, setExchangeRates] = useState([]);
  const [latestRate, setLatestRate] = useState(null);
  const [selectedPeriod, setSelectedPeriod] = useState('1day');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [isDarkMode, setIsDarkMode] = useState(true); // Default to dark mode

  // Helper function to safely parse timestamps
  const safeParseTimestamp = (timestamp) => {
    if (!timestamp) {
      return null;
    }

    // Convert to string if it's not already
    const timestampStr = String(timestamp).trim();

    if (!timestampStr) {
      return null;
    }

    // Handle timestamp parsing - add 'Z' if no timezone info
    let safeTimestamp = timestampStr;

    // Check if timestamp has timezone indicator
    // ISO 8601 formats: "2025-11-14T07:46:36Z" or "2025-11-14T07:46:36+00:00" or "2025-11-14T07:46:36-05:00"
    // Without timezone: "2025-11-14T07:46:36" or "2025-11-14T07:46:36.123456"
    const endsWithZ = safeTimestamp.endsWith('Z');
    const hasTimezoneOffset = /[+-]\d{2}:?\d{2}$/.test(safeTimestamp);
    const hasTimezone = endsWithZ || hasTimezoneOffset;

    // If no timezone, add 'Z' to indicate UTC
    if (!hasTimezone) {
      safeTimestamp = safeTimestamp + 'Z';
    }

    try {
      // Use native Date which is more forgiving with ISO formats
      const parsed = new Date(safeTimestamp);

      // Check if the parsed date is valid
      if (isNaN(parsed.getTime())) {
        console.warn('Invalid date parsed:', timestamp, '->', safeTimestamp);
        return null;
      }

      return parsed;
    } catch (error) {
      console.error('Error parsing timestamp:', timestamp, error);
      return null;
    }
  };

  const fetchExchangeRates = useCallback(async (period) => {
    try {
      setLoading(true);
      setError(null);

      let ratesResponse, latestResponse;

      // Fetch both endpoints, handling errors individually
      try {
        ratesResponse = await axios.get(`${API_BASE_URL}/api/exchange-rates?period=${period}`);
      } catch (err) {
        // If 404 or empty data, treat as no data available
        if (err.response && err.response.status === 404) {
          ratesResponse = { data: [] };
        } else {
          throw err;
        }
      }

      try {
        latestResponse = await axios.get(`${API_BASE_URL}/api/exchange-rates/latest`);
      } catch (err) {
        // If 404, treat as no data available
        if (err.response && err.response.status === 404) {
          latestResponse = { data: null };
        } else {
          throw err;
        }
      }

      // Check if we have any data
      const hasRates = ratesResponse.data && ratesResponse.data.length > 0;
      const hasLatest = latestResponse.data !== null;

      if (!hasRates && !hasLatest) {
        // No data available - show friendly message
        setError('No exchange rate data available yet. The first data point will be collected soon.');
        setExchangeRates([]);
        setLatestRate(null);
        return;
      }

      // Format data for chart
      const formattedRates = (ratesResponse.data || []).map(rate => {
        const parsedDate = safeParseTimestamp(rate.timestamp);

        let formattedTime = 'Invalid Date';
        if (parsedDate) {
          try {
            if (period === '1day') {
              formattedTime = format(parsedDate, 'HH:mm');
            } else if (period === '1week' || period === '30days') {
              formattedTime = format(parsedDate, 'MMM dd');
            } else if (period === '3months' || period === '6months' || period === '1year') {
              formattedTime = format(parsedDate, 'MMM yyyy');
            } else {
              formattedTime = format(parsedDate, 'MMM dd');
            }
          } catch (formatError) {
            console.error('Error formatting date:', formatError);
            formattedTime = 'Format Error';
          }
        }

        return {
          timestamp: rate.timestamp,
          rate: rate.rate,
          formattedTime: formattedTime,
          parsedDate: parsedDate // Store parsed date for tooltip
        };
      });

      setExchangeRates(formattedRates);
      setLatestRate(latestResponse.data);
    } catch (err) {
      console.error('Error fetching exchange rates:', err);

      // For all errors (404, network, etc.), show friendly message
      // Only show different message for server errors (500+)
      if (err.response && err.response.status >= 500) {
        // Server error - show retry message
        setError('Failed to fetch exchange rates. Please try again.');
      } else {
        // 404, network errors, or other client errors - show friendly no-data message
        setError('No exchange rate data available yet. The first data point will be collected soon.');
        setExchangeRates([]);
        setLatestRate(null);
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchExchangeRates(selectedPeriod);
  }, [selectedPeriod, fetchExchangeRates]);

  const handlePeriodChange = (period) => {
    setSelectedPeriod(period);
  };

  const toggleTheme = () => {
    setIsDarkMode(!isDarkMode);
  };


  const formatTooltipLabel = (label, payload) => {
    // Try to get the parsed date from the payload first
    let parsedDate = null;
    if (payload && payload.length > 0 && payload[0].payload && payload[0].payload.parsedDate) {
      parsedDate = payload[0].payload.parsedDate;
    }

    // If not found in payload, try parsing the label (fallback)
    if (!parsedDate) {
      // Check if label is a formatted time (like "10:04") or a timestamp
      // If it looks like a time (HH:mm format), we can't parse it directly
      if (typeof label === 'string' && /^\d{2}:\d{2}$/.test(label)) {
        // This is a formatted time, not a timestamp - can't parse it
        return label;
      }
      parsedDate = safeParseTimestamp(label);
    }

    if (!parsedDate) {
      return label || 'Invalid Date';
    }

    try {
      if (selectedPeriod === '1day') {
        return format(parsedDate, 'MMM dd, HH:mm');
      } else if (selectedPeriod === '1week' || selectedPeriod === '30days') {
        return format(parsedDate, 'MMM dd, yyyy');
      } else if (selectedPeriod === '3months' || selectedPeriod === '6months' || selectedPeriod === '1year') {
        return format(parsedDate, 'MMMM yyyy');
      } else {
        return format(parsedDate, 'MMM dd, yyyy');
      }
    } catch (formatError) {
      console.error('Error formatting tooltip date:', formatError);
      return label || 'Format Error';
    }
  };

  return (
    <div className={`container ${isDarkMode ? 'dark-mode' : 'light-mode'}`}>
      <div className="header">
        <div className="header-content">
          <div className="header-text">
            <h1>USD to PLN Exchange Rate Tracker</h1>
            <p>Real-time exchange rate monitoring with historical data visualization</p>
          </div>
          <button
            className={`theme-toggle ${isDarkMode ? 'dark' : 'light'}`}
            onClick={toggleTheme}
            title={`Switch to ${isDarkMode ? 'light' : 'dark'} mode`}
          >
            {isDarkMode ? '☀️' : '🌙'}
          </button>
        </div>
      </div>

      <div className="card">
        <div className="latest-rate">
          {latestRate && (
            <>
              <h2>Current Rate</h2>
              <div className="rate-value">
                1 USD = {latestRate.rate.toFixed(4)} PLN
              </div>
              <div className="rate-label">
                Last updated: {(() => {
                  const parsedDate = safeParseTimestamp(latestRate.timestamp);
                  if (parsedDate) {
                    try {
                      return format(parsedDate, 'MMM dd, yyyy HH:mm');
                    } catch (formatError) {
                      console.error('Error formatting latest rate date:', formatError);
                      return 'Format Error';
                    }
                  }
                  return 'Invalid Date';
                })()}
              </div>
            </>
          )}
        </div>

        <div className="controls">
          <button
            className={`period-button ${selectedPeriod === '1day' ? 'active' : ''}`}
            onClick={() => handlePeriodChange('1day')}
          >
            Last 24 Hours
          </button>
          <button
            className={`period-button ${selectedPeriod === '1week' ? 'active' : ''}`}
            onClick={() => handlePeriodChange('1week')}
          >
            Last 7 Days
          </button>
          <button
            className={`period-button ${selectedPeriod === '30days' ? 'active' : ''}`}
            onClick={() => handlePeriodChange('30days')}
          >
            Last 30 Days
          </button>
          <button
            className={`period-button ${selectedPeriod === '3months' ? 'active' : ''}`}
            onClick={() => handlePeriodChange('3months')}
          >
            Last 3 Months
          </button>
          <button
            className={`period-button ${selectedPeriod === '6months' ? 'active' : ''}`}
            onClick={() => handlePeriodChange('6months')}
          >
            Last 6 Months
          </button>
          <button
            className={`period-button ${selectedPeriod === '1year' ? 'active' : ''}`}
            onClick={() => handlePeriodChange('1year')}
          >
            Last Year
          </button>
        </div>

        <div className="chart-container">
          {loading && <div className="loading">Loading exchange rate data...</div>}

          {error && <div className="error">{error}</div>}

          {!loading && !error && exchangeRates.length === 0 && (
            <div className="no-data">No exchange rate data available for the selected period.</div>
          )}

          {!loading && !error && exchangeRates.length > 0 && (
            <>
              <h3 style={{
                marginBottom: '20px',
                color: isDarkMode ? '#e2e8f0' : '#2d3748',
                textAlign: 'center',
                transition: 'color 0.3s ease'
              }}>
                Exchange Rate History - {(() => {
                  const periodLabels = {
                    '1day': 'Last 24 Hours',
                    '1week': 'Last 7 Days',
                    '30days': 'Last 30 Days',
                    '3months': 'Last 3 Months',
                    '6months': 'Last 6 Months',
                    '1year': 'Last Year'
                  };
                  return periodLabels[selectedPeriod] || 'Historical Data';
                })()}
              </h3>
              <ResponsiveContainer width="100%" height={400}>
                <LineChart data={exchangeRates}>
                  <CartesianGrid strokeDasharray="3 3" stroke={isDarkMode ? "#4a5568" : "#e2e8f0"} />
                  <XAxis
                    dataKey="formattedTime"
                    stroke={isDarkMode ? "#a0aec0" : "#718096"}
                    fontSize={12}
                  />
                  <YAxis
                    stroke={isDarkMode ? "#a0aec0" : "#718096"}
                    fontSize={12}
                    domain={['dataMin - 0.01', 'dataMax + 0.01']}
                    tickFormatter={(value) => value.toFixed(4)}
                  />
                  <Tooltip
                    formatter={(value) => [`${value.toFixed(4)} PLN`, 'Rate']}
                    labelFormatter={formatTooltipLabel}
                    contentStyle={{
                      backgroundColor: isDarkMode ? '#2d3748' : 'white',
                      border: isDarkMode ? '1px solid #4a5568' : '1px solid #e2e8f0',
                      borderRadius: '8px',
                      boxShadow: isDarkMode ? '0 4px 12px rgba(0, 0, 0, 0.3)' : '0 4px 12px rgba(0, 0, 0, 0.1)',
                      color: isDarkMode ? '#e2e8f0' : '#2d3748'
                    }}
                  />
                  <Line
                    type="monotone"
                    dataKey="rate"
                    stroke="#667eea"
                    strokeWidth={3}
                    dot={{ fill: '#667eea', strokeWidth: 2, r: 4 }}
                    activeDot={{ r: 6, stroke: '#667eea', strokeWidth: 2 }}
                  />
                </LineChart>
              </ResponsiveContainer>
            </>
          )}
        </div>
      </div>
    </div>
  );
}

export default App;
