// Gmail AI Cleaner - Email Review Modal Functionality

class EmailReviewModal {
    constructor() {
        this.currentIndex = 0;
        this.emails = [];
        this.container = document.getElementById('emailReviewContainer');
        this.emailContainer = null;
        this.modalElement = null;
        this.prevButton = null;
        this.nextButton = null;
        this.trashButton = null;
        this.closeButton = null;
        this.summaryData = {
            totalReviewed: 0,
            totalTrashed: 0,
            trashedEmails: []
        };
        
        // Bind methods
        this.loadEmails = this.loadEmails.bind(this);
        this.createModal = this.createModal.bind(this);
        this.showEmail = this.showEmail.bind(this);
        this.prevEmail = this.prevEmail.bind(this);
        this.nextEmail = this.nextEmail.bind(this);
        this.trashEmail = this.trashEmail.bind(this);
        this.closeModal = this.closeModal.bind(this);
        this.showSummary = this.showSummary.bind(this);
        this.permanentlyDeleteEmails = this.permanentlyDeleteEmails.bind(this);
    }
    
    // Initialize the review modal with email data
    loadEmails(emails) {
        if (!emails || !emails.length) {
            console.error('No emails provided for review');
            return;
        }
        
        this.emails = emails;
        this.currentIndex = 0;
        this.summaryData = {
            totalReviewed: 0,
            totalTrashed: 0,
            trashedEmails: []
        };
        
        this.createModal();
        this.showEmail(0);
        
        // Show the modal
        this.modalElement.classList.add('active');
    }
    
    // Create the modal structure
    createModal() {
        // Create container if not exists
        if (!this.container) {
            this.container = document.createElement('div');
            this.container.id = 'emailReviewContainer';
            document.body.appendChild(this.container);
        }
        
        // Clear any existing content
        this.container.innerHTML = '';
        
        // Create modal structure
        const modalHTML = `
            <div class="email-modal" id="emailModal">
                <div class="email-modal-header">
                    <h5 class="email-modal-title">Review Email <span id="emailCounter">1/${this.emails.length}</span></h5>
                    <button type="button" class="email-modal-close" id="closeEmailModal">
                        <i class="fas fa-times"></i>
                    </button>
                </div>
                <div class="email-container" id="emailContainer">
                    <!-- Email items will be dynamically inserted here -->
                </div>
                <div class="email-actions">
                    <button class="email-action-btn prev" id="prevEmail" title="Previous Email">
                        <i class="fas fa-chevron-left fa-lg"></i>
                    </button>
                    <button class="email-action-btn trash" id="trashEmail" title="Move to Trash">
                        <i class="fas fa-trash-alt fa-lg"></i>
                    </button>
                    <button class="email-action-btn next" id="nextEmail" title="Skip/Next Email">
                        <i class="fas fa-chevron-right fa-lg"></i>
                    </button>
                </div>
            </div>
        `;
        
        this.container.innerHTML = modalHTML;
        
        // Get references to elements
        this.modalElement = document.getElementById('emailModal');
        this.emailContainer = document.getElementById('emailContainer');
        this.prevButton = document.getElementById('prevEmail');
        this.nextButton = document.getElementById('nextEmail');
        this.trashButton = document.getElementById('trashEmail');
        this.closeButton = document.getElementById('closeEmailModal');
        
        // Add event listeners
        this.prevButton.addEventListener('click', this.prevEmail);
        this.nextButton.addEventListener('click', this.nextEmail);
        this.trashButton.addEventListener('click', this.trashEmail);
        this.closeButton.addEventListener('click', this.closeModal);
        
        // Keyboard navigation
        document.addEventListener('keydown', (e) => {
            if (!this.modalElement.classList.contains('active')) return;
            
            if (e.key === 'ArrowLeft') {
                this.prevEmail();
            } else if (e.key === 'ArrowRight') {
                this.nextEmail();
            } else if (e.key === 'Delete' || e.key === 'Backspace') {
                this.trashEmail();
            } else if (e.key === 'Escape') {
                this.closeModal();
            }
        });
    }
    
    // Display a specific email
    showEmail(index) {
        if (index < 0 || index >= this.emails.length) return;
        
        const email = this.emails[index];
        this.currentIndex = index;
        
        // Update counter
        document.getElementById('emailCounter').textContent = `${index + 1}/${this.emails.length}`;
        
        // Create email item
        const emailItem = document.createElement('div');
        emailItem.className = 'email-item';
        emailItem.dataset.index = index;
        
        // Set category class
        const categoryClass = email.classification ? `category-${email.classification.category.toLowerCase()}` : '';
        
        emailItem.innerHTML = `
            <div class="email-header ${categoryClass}">
                <div class="email-subject">${email.subject || 'No Subject'}</div>
                <div class="email-category-pill ${categoryClass}">
                    ${email.classification ? email.classification.category : 'Unknown'}
                </div>
            </div>
            <div class="email-metadata">
                <div class="email-sender"><strong>From:</strong> ${email.sender || 'Unknown Sender'}</div>
                <div class="email-date"><strong>Date:</strong> ${email.date || 'Unknown Date'}</div>
                ${email.classification ? `<div class="email-ai-analysis"><strong>AI Analysis:</strong> ${email.classification.explanation}</div>` : ''}
            </div>
            <div class="email-content">
                ${email.body ? email.body.replace(/\n/g, '<br>') : email.snippet || 'No content available'}
            </div>
        `;
        
        // Clear container and add new email
        this.emailContainer.innerHTML = '';
        this.emailContainer.appendChild(emailItem);
        
        // Update button states
        this.prevButton.disabled = index === 0;
        this.nextButton.disabled = index === this.emails.length - 1;
        
        // Mark as reviewed
        this.summaryData.totalReviewed++;
    }
    
    // Navigate to previous email
    prevEmail() {
        if (this.currentIndex > 0) {
            const currentEmailEl = this.emailContainer.querySelector('.email-item');
            
            // Apply slide out animation
            currentEmailEl.classList.add('slide-out-next');
            
            // Wait for animation to complete
            setTimeout(() => {
                this.showEmail(this.currentIndex - 1);
                
                // Apply slide in animation to new email
                const newEmailEl = this.emailContainer.querySelector('.email-item');
                newEmailEl.classList.add('slide-in-prev');
                
                // Remove animation classes after they complete
                setTimeout(() => {
                    newEmailEl.classList.remove('slide-in-prev');
                }, 300);
            }, 300);
        }
    }
    
    // Navigate to next email
    nextEmail() {
        if (this.currentIndex < this.emails.length - 1) {
            const currentEmailEl = this.emailContainer.querySelector('.email-item');
            
            // Apply slide out animation
            currentEmailEl.classList.add('slide-out-prev');
            
            // Wait for animation to complete
            setTimeout(() => {
                this.showEmail(this.currentIndex + 1);
                
                // Apply slide in animation to new email
                const newEmailEl = this.emailContainer.querySelector('.email-item');
                newEmailEl.classList.add('slide-in-next');
                
                // Remove animation classes after they complete
                setTimeout(() => {
                    newEmailEl.classList.remove('slide-in-next');
                }, 300);
            }, 300);
        } else {
            // If this is the last email, show summary
            this.showSummary();
        }
    }
    
    // Mark current email for trash
    trashEmail() {
        const currentEmail = this.emails[this.currentIndex];
        
        // Add to trashed list if not already there
        if (!this.summaryData.trashedEmails.includes(currentEmail.id)) {
            this.summaryData.trashedEmails.push(currentEmail.id);
            this.summaryData.totalTrashed++;
        }
        
        // Apply trash animation to button
        this.trashButton.classList.add('trash-animation');
        setTimeout(() => {
            this.trashButton.classList.remove('trash-animation');
        }, 500);
        
        // Move to next email, or show summary if this was the last one
        if (this.currentIndex < this.emails.length - 1) {
            this.nextEmail();
        } else {
            this.showSummary();
        }
    }
    
    // Close the modal
    closeModal() {
        this.modalElement.classList.remove('active');
        
        // If some emails were reviewed but we're not at the end, ask if user wants to see summary
        if (this.summaryData.totalReviewed > 0 && this.currentIndex < this.emails.length - 1) {
            if (confirm('You have not finished reviewing all emails. Would you like to see a summary of your actions so far?')) {
                this.showSummary();
            }
        }
    }
    
    // Show review summary and offer to permanently delete trashed emails
    showSummary() {
        // Create a modal for the summary
        const summaryModalHTML = `
            <div class="modal fade" id="reviewSummaryModal" tabindex="-1" aria-labelledby="reviewSummaryModalLabel" aria-hidden="true">
                <div class="modal-dialog modal-lg">
                    <div class="modal-content">
                        <div class="modal-header bg-primary text-white">
                            <h5 class="modal-title" id="reviewSummaryModalLabel">Email Review Summary</h5>
                            <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Close"></button>
                        </div>
                        <div class="modal-body">
                            <div class="summary-stats mb-4">
                                <div class="row text-center">
                                    <div class="col-md-4">
                                        <div class="summary-stat-item">
                                            <div class="summary-stat-value">${this.emails.length}</div>
                                            <div class="summary-stat-label">Total Emails</div>
                                        </div>
                                    </div>
                                    <div class="col-md-4">
                                        <div class="summary-stat-item">
                                            <div class="summary-stat-value">${this.summaryData.totalReviewed}</div>
                                            <div class="summary-stat-label">Emails Reviewed</div>
                                        </div>
                                    </div>
                                    <div class="col-md-4">
                                        <div class="summary-stat-item">
                                            <div class="summary-stat-value">${this.summaryData.totalTrashed}</div>
                                            <div class="summary-stat-label">Emails Marked for Trash</div>
                                        </div>
                                    </div>
                                </div>
                            </div>
                            
                            ${this.summaryData.totalTrashed > 0 ? `
                                <div class="alert alert-info">
                                    <i class="fas fa-info-circle me-2"></i>
                                    <strong>${this.summaryData.totalTrashed} emails</strong> have been marked for deletion. 
                                    Click "Move to Trash" to move them to your Gmail trash folder.
                                </div>
                                <div class="trash-action-container text-center mb-4">
                                    <button type="button" class="btn btn-danger btn-lg" id="moveToTrashBtn">
                                        <i class="fas fa-trash-alt me-2"></i> Move to Trash
                                    </button>
                                </div>
                                <div class="permanent-delete-container text-center mt-4 mb-2">
                                    <p class="text-muted">After moving to trash, you can also permanently delete these emails:</p>
                                    <button type="button" class="btn btn-outline-danger" id="permanentDeleteBtn" disabled>
                                        <i class="fas fa-skull-crossbones me-2"></i> Permanently Delete
                                    </button>
                                    <div class="form-text text-muted">
                                        This button will become active after moving emails to trash
                                    </div>
                                </div>
                            ` : `
                                <div class="alert alert-success">
                                    <i class="fas fa-check-circle me-2"></i>
                                    No emails were marked for deletion. All reviewed emails will remain in your inbox.
                                </div>
                            `}
                        </div>
                        <div class="modal-footer">
                            <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">Close</button>
                            <a href="/dashboard" class="btn btn-primary">
                                <i class="fas fa-search me-2"></i> New Scan
                            </a>
                        </div>
                    </div>
                </div>
            </div>
        `;
        
        // Add the modal to the DOM
        const modalContainer = document.createElement('div');
        modalContainer.innerHTML = summaryModalHTML;
        document.body.appendChild(modalContainer);
        
        // Show the modal
        const summaryModal = new bootstrap.Modal(document.getElementById('reviewSummaryModal'));
        summaryModal.show();
        
        // Close the email review modal
        this.modalElement.classList.remove('active');
        
        // Add event listeners for trash and permanent delete
        if (this.summaryData.totalTrashed > 0) {
            const moveToTrashBtn = document.getElementById('moveToTrashBtn');
            const permanentDeleteBtn = document.getElementById('permanentDeleteBtn');
            
            moveToTrashBtn.addEventListener('click', () => {
                // Simulate moving to trash (in a real app, make an AJAX call to the server)
                moveToTrashBtn.disabled = true;
                moveToTrashBtn.innerHTML = '<i class="fas fa-spinner fa-spin me-2"></i> Processing...';
                
                // Simulate API call with timeout
                setTimeout(() => {
                    moveToTrashBtn.innerHTML = '<i class="fas fa-check me-2"></i> Moved to Trash';
                    moveToTrashBtn.classList.remove('btn-danger');
                    moveToTrashBtn.classList.add('btn-success');
                    
                    // Enable permanent delete
                    permanentDeleteBtn.disabled = false;
                }, 1500);
            });
            
            permanentDeleteBtn.addEventListener('click', this.permanentlyDeleteEmails);
        }
    }
    
    // Permanently delete the trashed emails
    permanentlyDeleteEmails() {
        // Show confirmation modal
        const confirmModal = new bootstrap.Modal(document.getElementById('permanentDeleteModal'));
        confirmModal.show();
        
        // Set up confirmation action
        const confirmButton = document.getElementById('confirmPermanentDelete');
        const originalText = confirmButton.innerHTML;
        
        confirmButton.addEventListener('click', () => {
            // Simulate permanently deleting
            confirmButton.disabled = true;
            confirmButton.innerHTML = '<i class="fas fa-spinner fa-spin me-2"></i> Deleting...';
            
            // Simulate API call with timeout
            setTimeout(() => {
                confirmModal.hide();
                
                // Reset button state
                confirmButton.disabled = false;
                confirmButton.innerHTML = originalText;
                
                // Show success message
                alert(`Successfully deleted ${this.summaryData.totalTrashed} emails permanently.`);
                
                // Refresh the page or redirect
                window.location.href = '/dashboard';
            }, 2000);
        });
    }
}

// Export the class
window.EmailReviewModal = EmailReviewModal;