# Email Inbox Cleaner Application

## Overview

An intelligent email management web application that integrates with Gmail to automatically categorize and clean up email inboxes. The application uses AI-powered classification via Mistral AI to intelligently sort emails into categories (Important, Newsletter, Promotional, Spam) and provides advanced domain-based filtering for emails that haven't been opened for 30+ days. Features a web-based dashboard for managing email cleanup operations with OAuth2 authentication for secure Gmail access.

## User Preferences

Preferred communication style: Simple, everyday language.

## System Architecture

**Application Type**: Flask web application with Gmail API integration
**Language**: Python 3
**Architecture Pattern**: MVC web application with AI-powered email classification

**Core Components**:
- **Flask Web Framework**: Main application server with route handlers and template rendering
- **Gmail API Integration**: OAuth2 authentication and email retrieval/management
- **Mistral AI Classification**: AI-powered email categorization using natural language processing
- **Session Management**: File-based session storage for handling large email datasets
- **Domain Intelligence**: Advanced filtering based on email engagement patterns
- **Web Dashboard**: Interactive UI for email scanning, reviewing, and bulk operations

**Key Features**:
- **Smart Email Classification**: Uses Mistral AI to categorize emails into meaningful groups
- **Domain-Based Auto-Filtering**: Automatically flags spam from domains with 30+ days of unopened emails
- **Bulk Operations**: Move emails to trash, archive, or apply labels in bulk
- **Email Review Interface**: Preview and manually adjust AI classifications before taking action
- **Progress Tracking**: Real-time scanning progress and comprehensive statistics
- **Secure Authentication**: OAuth2 integration with Google for secure Gmail access

**Data Flow**:
1. User authenticates via Google OAuth2
2. Configure scan parameters (email count, age threshold)
3. Retrieve emails from Gmail API based on criteria
4. AI classification using Mistral with domain intelligence
5. Present categorized results in web dashboard
6. User reviews and confirms bulk actions
7. Execute email management operations via Gmail API

## External Dependencies

**Runtime Dependencies**:
- Flask 3.1.0+ (web framework)
- Google API Python Client 2.165.0+ (Gmail integration)
- Google Auth 2.38.0+ (OAuth2 authentication)
- Google Auth OAuthLib 1.2.1+ (OAuth2 flow management)
- Mistral AI 0.4.2 (AI email classification)
- Python Dotenv 1.0.1+ (environment variable management)
- Werkzeug 3.1.3+ (WSGI utilities and middleware)

**External Services**:
- **Gmail API**: Email retrieval, management, and OAuth2 authentication
- **Mistral AI API**: Email content analysis and intelligent categorization
- **Google OAuth2**: Secure user authentication and authorization

**Configuration Requirements**:
- Google Cloud Console project with Gmail API enabled
- OAuth2 credentials (credentials.json)
- Mistral AI API key
- Environment variables for secure configuration

The application requires active internet connection for API integrations and processes sensitive email data with proper security measures.