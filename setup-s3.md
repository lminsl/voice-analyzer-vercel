# S3 Storage Setup Instructions

## 1. Create S3 Bucket

1. Go to AWS Console → S3
2. Create new bucket: `voice-analyzer-data` (or your preferred name)
3. Region: `us-east-1` (or your preferred region)
4. Block all public access: **ENABLED** (keep private)
5. Versioning: **DISABLED** (optional)

## 2. Create IAM User

1. Go to AWS Console → IAM → Users
2. Create user: `voice-analyzer-vercel`
3. Attach permissions policy:

```json
{
    "Version": "2012-10-17",
    "Statement": [
        {
            "Effect": "Allow",
            "Action": [
                "s3:GetObject",
                "s3:PutObject",
                "s3:DeleteObject",
                "s3:ListBucket"
            ],
            "Resource": [
                "arn:aws:s3:::voice-analyzer-data",
                "arn:aws:s3:::voice-analyzer-data/*"
            ]
        }
    ]
}
```

4. Create access key → Save ACCESS_KEY_ID and SECRET_ACCESS_KEY

## 3. Bucket Structure

```
voice-analyzer-data/
├── data/                    # Audio files (.m4a)
│   ├── 20250905142532.m4a
│   └── 20250906143021.m4a
└── output/
    └── json/               # Analysis results (.json)
        ├── 20250905142532.json
        └── 20250906143021.json
```

## 4. Migration Script

Run this script to migrate existing data from local to S3:

```bash
# Copy existing data
aws s3 sync data/ s3://voice-analyzer-data/data/
aws s3 sync output/json/ s3://voice-analyzer-data/output/json/
```

## 5. Environment Variables

Add to Vercel dashboard:
- `AWS_ACCESS_KEY_ID`
- `AWS_SECRET_ACCESS_KEY`
- `AWS_REGION`
- `S3_BUCKET_NAME`