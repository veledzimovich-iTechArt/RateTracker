# USD to PLN Exchange Rate Tracker

A real-time exchange rate tracking application built with FastAPI and React that collects USD to PLN exchange rates every 5 minutes and displays them with interactive charts.

## Features

- **Real-time Data Collection**: Automatically fetches USD to PLN exchange rates every 5 minutes
- **Historical Visualization**: Interactive charts showing exchange rate trends
- **Time Period Selection**: View data for the last 24 hours or 7 days
- **Modern UI**: Beautiful, responsive interface with gradient backgrounds and smooth animations
- **Free API**: Uses exchangerate-api.com (free tier with 1500 requests/month)

## Tech Stack

### Backend
- **FastAPI**: Modern, fast web framework for building APIs
- **SQLAlchemy**: SQL toolkit and ORM
- **APScheduler**: Advanced Python Scheduler for periodic tasks
- **SQLite**: Lightweight database (easily configurable for PostgreSQL)

### Frontend
- **React**: JavaScript library for building user interfaces
- **Recharts**: Composable charting library for React
- **Axios**: HTTP client for API requests
- **Date-fns**: Modern JavaScript date utility library

## Installation & Setup

### Prerequisites
- Python 3.8+
- Node.js 16+
- npm or yarn

### Backend Setup

1. Navigate to the project root directory:
```bash
cd /Users/aliaksandr/Documents/AWS/ReactAI
```

2. Create a virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install Python dependencies:
```bash
pip install -r requirements.txt
```

4. Start the FastAPI backend:
```bash
cd backend
python main.py
```

The backend will be available at `http://localhost:8000`

### Frontend Setup

1. Navigate to the frontend directory:
```bash
cd frontend
```

2. Install Node.js dependencies:
```bash
npm install
```

3. Start the React development server:
```bash
npm start
```

The frontend will be available at `http://localhost:3000`

## API Endpoints

- `GET /` - API root endpoint
- `GET /api/exchange-rates?period={1day|1week}` - Get historical exchange rates
- `GET /api/exchange-rates/latest` - Get the latest exchange rate

## Configuration

### Database
The application uses SQLite by default for development. To use PostgreSQL in production:

1. Set the `DATABASE_URL` environment variable:
```bash
export DATABASE_URL="postgresql://username:password@localhost/dbname"
```

2. Update the database configuration in `backend/database.py`

### Exchange Rate API
The application uses [exchangerate-api.com](https://exchangerate-api.com/) which provides:
- Free tier: 1500 requests per month
- No API key required
- Real-time exchange rates

## Usage

1. Start both the backend and frontend servers
2. Open your browser and navigate to `http://localhost:3000`
3. The application will automatically start collecting exchange rate data
4. Use the period buttons to switch between 1-day and 1-week views
5. The chart will update automatically as new data is collected

## Project Structure

```
ReactAI/
├── backend/
│   ├── main.py              # FastAPI application
│   ├── database.py          # Database configuration
│   ├── models.py            # SQLAlchemy models
│   ├── schemas.py           # Pydantic schemas
│   └── config.py            # Configuration settings
├── frontend/
│   ├── public/
│   │   └── index.html
│   ├── src/
│   │   ├── App.js           # Main React component
│   │   ├── index.js         # React entry point
│   │   └── index.css        # Global styles
│   └── package.json
├── requirements.txt         # Python dependencies
└── README.md
```

## Features in Detail

### Automatic Data Collection
- The backend uses APScheduler to fetch exchange rates every 5 minutes
- Data is stored in a SQLite database with timestamps
- The scheduler starts automatically when the FastAPI server starts

### Interactive Charts
- Built with Recharts for smooth, responsive visualizations
- Hover tooltips show exact values and timestamps
- Different time formats for 1-day vs 1-week views
- Responsive design that works on mobile devices

### Modern UI Design
- Gradient background with glassmorphism effects
- Smooth animations and hover effects
- Responsive layout that adapts to different screen sizes
- Clean, modern typography and color scheme

## Development

### Adding New Features
1. Backend: Add new endpoints in `main.py` and corresponding schemas in `schemas.py`
2. Frontend: Create new components in the `src/` directory
3. Database: Add new models in `models.py` and run migrations

### Testing
- Backend: Use FastAPI's built-in testing capabilities
- Frontend: Use React Testing Library for component tests

## Deployment

### Backend Deployment
- Deploy to platforms like Heroku, Railway, or AWS
- Set environment variables for database and other configurations
- Use a production WSGI server like Gunicorn

### Frontend Deployment
- Build the React app: `npm run build`
- Deploy the `build/` folder to static hosting services like Netlify or Vercel
- Update the API base URL for production

## License

This project is open source and available under the MIT License.
