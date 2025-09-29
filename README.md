# Voice Analyzer - Vercel Deployment

This is the Vercel-hosted version of the Voice Recording Analysis System, migrated from the local Flask application.

## Architecture

- **Frontend**: Static HTML/CSS/JS served by Vercel
- **Backend**: Serverless functions (Python) on Vercel
- **Storage**: AWS S3 for audio files and analysis results
- **Authentication**: JWT-based email whitelist system

## Deployment Steps

### 1. Set up AWS S3 Storage
```bash
# Follow instructions in setup-s3.md
# - Create S3 bucket
# - Create IAM user with bucket permissions
# - Migrate existing data to S3
```

### 2. Deploy to Vercel

1. **Connect Repository**:
   - Import project to Vercel from GitHub
   - Connect to this repository

2. **Configure Environment Variables** in Vercel Dashboard:
   ```
   AWS_ACCESS_KEY_ID=your_aws_access_key
   AWS_SECRET_ACCESS_KEY=your_aws_secret_key
   AWS_REGION=us-east-1
   S3_BUCKET_NAME=voice-analyzer-data

   GOOGLE_API_KEY_1=your_gemini_api_key_1
   GOOGLE_API_KEY_2=your_gemini_api_key_2
   GOOGLE_API_KEY_3=your_gemini_api_key_3
   GOOGLE_API_KEY_4=your_gemini_api_key_4

   ALLOWED_EMAILS=your-email@example.com,another@example.com
   AUTH_SECRET=your_random_secret_key_here
   ```

3. **Deploy**:
   - Vercel will automatically build and deploy
   - Access at: `https://your-project.vercel.app`

### 3. Custom Domain Integration

To integrate with your existing `lminsl.github.io`:

**Option A: Subdomain**
- Add DNS record: `voice.lminsl.github.io` → Vercel
- Configure in Vercel: Custom Domain settings

**Option B: Subdirectory Proxy**
- Add link from your Hugo site to the Vercel app
- Update Hugo config to include navigation link

## File Structure

```
voice-analyzer-vercel/
├── api/                    # Serverless functions
│   ├── recordings.py      # GET /api/recordings
│   ├── search.py          # GET /api/search
│   ├── analyze.py         # POST /api/analyze
│   └── auth.py            # Authentication endpoints
├── index.html             # Main dashboard
├── login.html             # Authentication page
├── vercel.json            # Vercel configuration
├── requirements.txt       # Python dependencies
└── .env.example           # Environment variables template
```

## Authentication

- Access requires email to be in `ALLOWED_EMAILS` environment variable
- JWT tokens valid for 30 days
- Automatic redirect to login if unauthenticated

## API Endpoints

- `GET /api/recordings` - List all recordings
- `GET /api/recordings/:id` - Get recording details
- `GET /api/search?q=query` - Search recordings
- `POST /api/analyze` - Upload and analyze new audio
- `POST /api/auth/check` - Email access verification
- `POST /api/auth/verify` - Token validation

## Security Features

- **Private S3 storage** - Audio files never exposed publicly
- **Email whitelist** - Only authorized users can access
- **JWT authentication** - Secure session management
- **CORS protection** - API only accessible from authorized domains

## Migration from Local System

1. **Data Migration**: Use AWS CLI to sync local `data/` and `output/` to S3
2. **API Keys**: Same Gemini API keys work with new system
3. **Functionality**: All original features preserved (search, analysis, custom prompts)

## Development

For local development:
1. Clone repository
2. Copy `.env.example` to `.env` and configure
3. Install: `pip install -r requirements.txt`
4. Run: `vercel dev`

## Troubleshooting

- **Auth errors**: Check `ALLOWED_EMAILS` and `AUTH_SECRET` in environment
- **S3 errors**: Verify AWS credentials and bucket permissions
- **API errors**: Check Vercel function logs in dashboard