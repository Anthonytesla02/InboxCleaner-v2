// Gmail AI Cleaner - Dashboard Functionality

document.addEventListener('DOMContentLoaded', function() {
    // Initialize tooltips
    const tooltips = [].slice.call(document.querySelectorAll('[data-bs-toggle="tooltip"]'));
    tooltips.forEach(tooltip => {
        new bootstrap.Tooltip(tooltip);
    });
    
    // Initialize popovers
    const popovers = [].slice.call(document.querySelectorAll('[data-bs-toggle="popover"]'));
    popovers.forEach(popover => {
        new bootstrap.Popover(popover);
    });
    
    // Email scanning functionality
    initializeScanFunctionality();
    
    // Category management
    initializeCategoryManagement();
});

// Initialize email scanning functionality
function initializeScanFunctionality() {
    const scanForm = document.getElementById('scanForm');
    if (!scanForm) return;
    
    const scanButton = document.getElementById('scanButton');
    const scanButtonText = document.getElementById('scanButtonText');
    const scanSpinner = document.getElementById('scanSpinner');
    const scanProgress = document.getElementById('scanProgress');
    const scanProgressBar = document.getElementById('scanProgressBar');
    const scanProgressText = document.getElementById('scanProgressText');
    const scanProgressCount = document.getElementById('scanProgressCount');
    const cancelScanButton = document.getElementById('cancelScanButton');
    
    // Fetch emails with parameters
    function fetchEmails(days, limit) {
        const startTime = new Date().getTime();
        let progress = 0;
        let isCancelled = false;
        
        // Show progress UI
        scanButton.disabled = true;
        scanButtonText.textContent = "Scanning...";
        scanSpinner.classList.remove('d-none');
        scanProgress.classList.remove('d-none');
        
        // Function to perform the actual fetch
        function performFetch() {
            // In a real implementation, this would be an AJAX call to the server
            // Here we're simulating the process with setTimeout
            const simulatedFetchTime = 8000; // 8 seconds
            const updateInterval = 200; // 200ms
            let elapsed = 0;
            
            const progressTimer = setInterval(() => {
                if (isCancelled) {
                    clearInterval(progressTimer);
                    return;
                }
                
                elapsed += updateInterval;
                progress = Math.min(95, (elapsed / simulatedFetchTime) * 100); // Max at 95% until completion
                
                // Update progress bar
                scanProgressBar.style.width = progress + '%';
                scanProgressText.textContent = 'Scanning emails...';
                
                // Update count display - simulate scanning progress
                const currentCount = Math.floor((progress / 100) * limit);
                scanProgressCount.textContent = `${currentCount}/${limit}`;
                
                if (elapsed >= simulatedFetchTime) {
                    clearInterval(progressTimer);
                    completeScanning();
                }
            }, updateInterval);
            
            // Setup cancel functionality
            cancelScanButton.addEventListener('click', function() {
                isCancelled = true;
                clearInterval(progressTimer);
                resetScanUI();
            });
        }
        
        // Function to reset UI when cancelled
        function resetScanUI() {
            scanButton.disabled = false;
            scanButtonText.textContent = "Start Scanning";
            scanSpinner.classList.add('d-none');
            scanProgress.classList.add('d-none');
            scanProgressBar.style.width = '0%';
            scanProgressBar.classList.remove('bg-success');
        }
        
        // Function to complete the scanning process
        function completeScanning() {
            // Simulate fetching categories from a real server response
            progress = 100;
            scanProgressBar.style.width = '100%';
            scanProgressBar.classList.add('bg-success');
            scanProgressText.textContent = 'Scan complete!';
            scanProgressCount.textContent = `${limit}/${limit}`;
            
            setTimeout(() => {
                // In a real implementation, redirect to the results page
                // Here we'll create mock data and show in a modal
                createMockResults();
            }, 1000);
        }
        
        // Attempt to fetch data with backoff for failures
        function attemptFetch(retries = 3, backoff = 1000) {
            try {
                performFetch();
            } catch (error) {
                console.error('Error fetching emails:', error);
                if (retries > 0) {
                    setTimeout(() => {
                        attemptFetch(retries - 1, backoff * 1.5);
                    }, backoff);
                } else {
                    showError('Failed to scan emails. Please try again later.');
                    resetScanUI();
                }
            }
        }
        
        // Start the fetch process
        attemptFetch();
    }
    
    // Classify emails using AI
    function classifyEmails() {
        // In a real implementation, this would call the server-side AI
        // Here we create some mock data to demonstrate the UI
        return new Promise((resolve) => {
            setTimeout(() => {
                const categories = {
                    important: Math.floor(Math.random() * 20) + 5,
                    newsletter: Math.floor(Math.random() * 30) + 10,
                    promotional: Math.floor(Math.random() * 30) + 15,
                    spam: Math.floor(Math.random() * 20) + 5
                };
                
                const mockEmails = generateMockEmails(categories);
                resolve({ categories, emails: mockEmails });
            }, 2000);
        });
    }
    
    // Function to create mock results and show the review modal
    function createMockResults() {
        // Show loading in the progress area
        scanProgressText.textContent = 'Analyzing with AI...';
        
        // Call the classification function (in a real app, this would be a server call)
        classifyEmails().then(result => {
            // Hide progress UI
            scanProgress.classList.add('d-none');
            resetScanButton();
            
            // Create a summary of categories
            createCategorySummary(result.categories);
            
            // Initialize the email review modal
            const reviewModal = new EmailReviewModal();
            reviewModal.loadEmails(result.emails);
        }).catch(error => {
            console.error('Error classifying emails:', error);
            showError('Failed to analyze emails. Please try again later.');
            resetScanButton();
        });
    }
    
    // Create a summary display of the categories
    function createCategorySummary(counts) {
        // Calculate total
        const total = Object.values(counts).reduce((sum, count) => sum + count, 0);
        
        // Create summary modal
        const summaryHtml = `
            <div class="modal fade" id="categorySummaryModal" tabindex="-1" aria-labelledby="categorySummaryModalLabel" aria-hidden="true">
                <div class="modal-dialog modal-lg">
                    <div class="modal-content">
                        <div class="modal-header bg-primary text-white">
                            <h5 class="modal-title" id="categorySummaryModalLabel">
                                <i class="fas fa-robot me-2"></i> AI Classification Results
                            </h5>
                            <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Close"></button>
                        </div>
                        <div class="modal-body">
                            <div class="row text-center mb-4">
                                <div class="col-md-12">
                                    <div class="display-4 fw-bold text-primary">${total}</div>
                                    <p class="lead">Emails Analyzed</p>
                                </div>
                            </div>
                            
                            <div class="category-summary">
                                <div class="row">
                                    <div class="col-md-3 mb-3">
                                        <div class="card bg-light h-100">
                                            <div class="card-body text-center">
                                                <div class="display-5 text-success">${counts.important}</div>
                                                <h5 class="mt-2">
                                                    <i class="fas fa-check-circle me-1"></i> Important
                                                </h5>
                                                <p class="text-muted small">Keep these in your inbox</p>
                                            </div>
                                        </div>
                                    </div>
                                    <div class="col-md-3 mb-3">
                                        <div class="card bg-light h-100">
                                            <div class="card-body text-center">
                                                <div class="display-5 text-warning">${counts.newsletter}</div>
                                                <h5 class="mt-2">
                                                    <i class="fas fa-newspaper me-1"></i> Newsletter
                                                </h5>
                                                <p class="text-muted small">Regular subscriptions</p>
                                            </div>
                                        </div>
                                    </div>
                                    <div class="col-md-3 mb-3">
                                        <div class="card bg-light h-100">
                                            <div class="card-body text-center">
                                                <div class="display-5 text-info">${counts.promotional}</div>
                                                <h5 class="mt-2">
                                                    <i class="fas fa-tag me-1"></i> Promotional
                                                </h5>
                                                <p class="text-muted small">Marketing emails</p>
                                            </div>
                                        </div>
                                    </div>
                                    <div class="col-md-3 mb-3">
                                        <div class="card bg-light h-100">
                                            <div class="card-body text-center">
                                                <div class="display-5 text-danger">${counts.spam}</div>
                                                <h5 class="mt-2">
                                                    <i class="fas fa-ban me-1"></i> Spam
                                                </h5>
                                                <p class="text-muted small">Unwanted content</p>
                                            </div>
                                        </div>
                                    </div>
                                </div>
                            </div>
                            
                            <div class="alert alert-info mt-4">
                                <i class="fas fa-info-circle me-2"></i>
                                <strong>Next step:</strong> 
                                Review the emails identified by our AI and decide whether to keep or trash them.
                            </div>
                        </div>
                        <div class="modal-footer">
                            <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">Close</button>
                            <button type="button" class="btn btn-primary" id="startReviewBtn">
                                <i class="fas fa-search me-2"></i> Start Review
                            </button>
                        </div>
                    </div>
                </div>
            </div>
        `;
        
        // Add to the page
        const summaryContainer = document.createElement('div');
        summaryContainer.innerHTML = summaryHtml;
        document.body.appendChild(summaryContainer);
        
        // Show the modal
        const summaryModal = new bootstrap.Modal(document.getElementById('categorySummaryModal'));
        summaryModal.show();
        
        // Close button handler
        document.getElementById('startReviewBtn').addEventListener('click', () => {
            summaryModal.hide();
        });
    }
    
    // Generate mock emails for demonstration
    function generateMockEmails(categories) {
        const mockEmails = [];
        const currentTime = new Date();
        
        // Helper to get random date in the past
        function getRandomPastDate(maxDaysAgo) {
            const daysAgo = Math.floor(Math.random() * maxDaysAgo) + 1;
            const date = new Date(currentTime);
            date.setDate(date.getDate() - daysAgo);
            return date.toLocaleDateString('en-US', { 
                year: 'numeric', 
                month: 'short', 
                day: 'numeric',
                hour: '2-digit',
                minute: '2-digit'
            });
        }
        
        // Sample sender domains
        const domains = ['gmail.com', 'yahoo.com', 'outlook.com', 'company.com', 'newsletter.com', 'marketing.com'];
        
        // Sample names
        const names = ['John', 'Jane', 'Alice', 'Bob', 'Charlie', 'Diana', 'Edward', 'Fiona'];
        
        // Sample subjects by category
        const subjects = {
            important: [
                'Your Account Statement',
                'Interview Follow-up',
                'Project Deadline Update',
                'Family Vacation Plans',
                'Important: Your Order #12345',
                'Urgent: Please Review Document',
                'Medical Appointment Reminder',
                'Tax Document Available'
            ],
            newsletter: [
                'Weekly Tech Digest',
                'Your Monthly Newsletter',
                'Industry Updates - March 2023',
                'Weekly Roundup: Top Stories',
                'Your Daily News Summary',
                'This Week in Science',
                'Financial Markets Update',
                'Weekend Reading List'
            ],
            promotional: [
                'Special Offer Just For You!',
                '50% OFF Today Only!',
                'Your Exclusive Discount',
                'New Products You\'ll Love',
                'Flash Sale Ending Soon',
                'Members-Only Deal',
                'Check Out These Hot Deals',
                'Limited Time Offer Inside'
            ],
            spam: [
                'You Won a Million Dollars!',
                'Urgent: Your Account is Compromised',
                'Increase Your Metabolism Overnight',
                'Make Money Fast Working From Home',
                'You\'ve Been Selected Randomly',
                'Miracle Weight Loss Solution',
                'Congratulations! You\'re Our Lucky Winner',
                'Attention: Your Payment is Overdue'
            ]
        };
        
        // Sample content snippets
        const contentSnippets = {
            important: [
                'Please review the attached document and provide your feedback by Friday.',
                'Your recent order has been processed and will be shipped within 2 business days.',
                'We need to discuss the project timeline in our meeting tomorrow.',
                'Your account statement for the month of March is now available.',
                'This is a reminder about your upcoming appointment on Thursday at 2 PM.'
            ],
            newsletter: [
                'In this week\'s edition: Tech news, industry trends, and upcoming events you won\'t want to miss.',
                'Top stories: 1. Industry growth surpasses expectations. 2. New regulations announced. 3. Expert interviews.',
                'Welcome to your monthly newsletter! We\'ve curated the most important updates just for you.',
                'The latest research findings, expert opinions, and upcoming conferences in your field.',
                'Stay up-to-date with market trends, investment opportunities, and economic forecasts.'
            ],
            promotional: [
                'SALE ENDING SOON! Use code SAVE50 for an additional 50% off all clearance items.',
                'Exclusive offer for our valued customers: Buy one, get one free on all products.',
                'New collection just arrived! Be the first to shop these trending styles.',
                'Your member rewards are waiting! Log in now to claim your special discount.',
                'Limited time offer: Free shipping on all orders over $25. Shop now!'
            ],
            spam: [
                'Congratulations! You\'ve been selected as our lucky winner. Click here to claim your prize now!',
                'URGENT: Your account has been compromised. Verify your information immediately to prevent unauthorized access.',
                'Amazing weight loss secret revealed! Lose 20 pounds in 2 weeks without diet or exercise!',
                'Make $1000 daily working from home! No experience needed. Limited positions available.',
                'Your computer may be infected with viruses. Download our free scanner now to protect your system.'
            ]
        };
        
        // AI explanations by category
        const explanations = {
            important: [
                'This appears to be a personal or work-related communication with specific details relevant to you.',
                'The email contains information about an account, order, or service you likely use.',
                'Based on the content and sender, this email requires your attention or action.',
                'This email contains personalized information and appears to be specifically addressed to you.'
            ],
            newsletter: [
                'This is a recurring informational email from a subscription service you signed up for.',
                'The format and content suggest this is a regular newsletter with curated content.',
                'This appears to be a periodic update from a service you\'ve subscribed to.',
                'The content is informational in nature and follows a newsletter format.'
            ],
            promotional: [
                'This email contains marketing content and promotional offers from a commercial sender.',
                'The language and formatting suggest this is a marketing email promoting products or services.',
                'This appears to be a sales or promotional message with discounts or special offers.',
                'The content focuses on selling products or services rather than providing essential information.'
            ],
            spam: [
                'This email contains suspicious claims, urgent requests, or unrealistic offers typical of spam.',
                'The sender is unverified and the content contains red flags associated with deceptive emails.',
                'This message shows multiple characteristics of unsolicited or potentially harmful content.',
                'The urgent tone and unrealistic claims suggest this is likely unwanted or deceptive content.'
            ]
        };
        
        // Create emails for each category
        Object.entries(categories).forEach(([category, count]) => {
            for (let i = 0; i < count; i++) {
                const randomName = names[Math.floor(Math.random() * names.length)];
                const randomDomain = domains[Math.floor(Math.random() * domains.length)];
                const subjectList = subjects[category];
                const randomSubject = subjectList[Math.floor(Math.random() * subjectList.length)];
                const contentList = contentSnippets[category];
                const randomContent = contentList[Math.floor(Math.random() * contentList.length)];
                const explanationList = explanations[category];
                const randomExplanation = explanationList[Math.floor(Math.random() * explanationList.length)];
                
                mockEmails.push({
                    id: `mock-${category}-${i}`,
                    subject: randomSubject,
                    sender: `${randomName} <${randomName.toLowerCase()}@${randomDomain}>`,
                    date: getRandomPastDate(30),
                    snippet: randomContent.substring(0, 100) + '...',
                    body: randomContent,
                    classification: {
                        category: category.charAt(0).toUpperCase() + category.slice(1),
                        confidence: Math.floor(Math.random() * 30) + 70, // 70-99%
                        explanation: randomExplanation
                    }
                });
            }
        });
        
        // Shuffle the array to mix categories
        return mockEmails.sort(() => Math.random() - 0.5);
    }
    
    // Show a specific category
    function showCategory(category) {
        // In a real implementation, this would filter the results
        console.log(`Showing category: ${category}`);
    }
    
    // Perform batch action on a category
    function performBatchAction(action, category) {
        // In a real implementation, this would perform the action via AJAX
        console.log(`Performing ${action} on ${category}`);
    }
    
    // Show error message
    function showError(message) {
        const errorHtml = `
            <div class="alert alert-danger alert-dismissible fade show mt-3" role="alert">
                <i class="fas fa-exclamation-circle me-2"></i>
                ${message}
                <button type="button" class="btn-close" data-bs-dismiss="alert" aria-label="Close"></button>
            </div>
        `;
        
        const errorContainer = document.createElement('div');
        errorContainer.innerHTML = errorHtml;
        scanForm.parentNode.insertBefore(errorContainer, scanForm.nextSibling);
    }
    
    // Reset the scan button
    function resetScanButton() {
        scanButton.disabled = false;
        scanButtonText.textContent = "Start Scanning";
        scanSpinner.classList.add('d-none');
    }
    
    // Form submission handler
    if (scanForm) {
        scanForm.addEventListener('submit', function(e) {
            e.preventDefault();
            
            const emailCount = parseInt(document.getElementById('email_count').value);
            const daysOld = parseInt(document.getElementById('days_old').value);
            
            if (isNaN(emailCount) || emailCount < 10 || emailCount > 500) {
                showError('Please enter a valid number of emails (10-500).');
                return;
            }
            
            if (isNaN(daysOld) || daysOld < 1 || daysOld > 365) {
                showError('Please enter a valid number of days (1-365).');
                return;
            }
            
            fetchEmails(daysOld, emailCount);
        });
    }
}

// Initialize category management and filtering
function initializeCategoryManagement() {
    const categoryPills = document.querySelectorAll('.category-pill');
    if (!categoryPills.length) return;
    
    categoryPills.forEach(pill => {
        pill.addEventListener('click', function() {
            const category = this.textContent.trim().split(' ')[0].toLowerCase();
            console.log(`Selected category: ${category}`);
            // In a real implementation, this would filter results
        });
    });
}

// Utility functions for DOM manipulation
function showElement(element) {
    if (typeof element === 'string') element = document.querySelector(element);
    if (element) element.classList.remove('d-none');
}

function hideElement(element) {
    if (typeof element === 'string') element = document.querySelector(element);
    if (element) element.classList.add('d-none');
}

// Helper functions for categories
function getCategoryColor(category) {
    const colors = {
        'important': 'success',
        'newsletter': 'warning',
        'promotional': 'info',
        'spam': 'danger',
        'error': 'secondary'
    };
    return colors[category.toLowerCase()] || 'secondary';
}

function getCategoryDescription(category) {
    const descriptions = {
        'important': 'Personal or critical emails you should keep',
        'newsletter': 'Recurring content you might want to read',
        'promotional': 'Marketing emails from legitimate sources',
        'spam': 'Unwanted, deceptive, or useless emails',
        'error': 'Could not be classified'
    };
    return descriptions[category.toLowerCase()] || 'Uncategorized email';
}