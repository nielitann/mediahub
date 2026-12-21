document.addEventListener('DOMContentLoaded', function() {
    console.log('Загрузка компонентов...');

    initNavigation();

    setTimeout(() => {
        initHeroCarousel();
        initWorksCarousel();
        initModals();
        initVideoPlayer();
        initFeedbackForm();
    }, 100);
});

function initNavigation() {
    const burger = document.getElementById('burger');
    const sideMenu = document.getElementById('sideMenu');

    if (burger && sideMenu) {
        burger.addEventListener('click', function() {
            this.classList.toggle('active');
            sideMenu.classList.toggle('active');
        });
    }

    const menuItems = document.querySelectorAll('.menu-item');
    menuItems.forEach(item => {
        item.addEventListener('click', function(e) {
            if (this.getAttribute('href').startsWith('#')) {
                e.preventDefault();
                const target = document.querySelector(this.getAttribute('href'));
                if (target) {
                    target.scrollIntoView({ behavior: 'smooth' });
                }
            }
            if (burger && sideMenu) {
                burger.classList.remove('active');
                sideMenu.classList.remove('active');
            }
        });
    });
}

function initHeroCarousel() {
    const track = document.querySelector('.carousel-track');
    if (!track || track.children.length <= 1) return;

    let currentIndex = 0;
    const slides = track.children;
    const totalSlides = slides.length;
    let carouselInterval = null;

    function nextSlide() {
        currentIndex = (currentIndex + 1) % totalSlides;
        updateCarousel();
    }

    function updateCarousel() {
        track.style.transform = `translateX(-${currentIndex * 100}%)`;
    }

    function startCarousel() {
        stopCarousel();
        carouselInterval = setInterval(nextSlide, 5000);
    }

    function stopCarousel() {
        if (carouselInterval) {
            clearInterval(carouselInterval);
            carouselInterval = null;
        }
    }

    track.addEventListener('mouseenter', stopCarousel);
    track.addEventListener('mouseleave', startCarousel);

    document.addEventListener('visibilitychange', function() {
        if (document.hidden) {
            stopCarousel();
        } else {
            startCarousel();
        }
    });

    startCarousel();
}

function initWorksCarousel() {
    const track = document.querySelector('.film-track');
    if (!track) return;

    let position = 0;
    const speed = 0.5;
    let animationId = null;

    function animate() {
        position -= speed;

        const trackWidth = track.scrollWidth / 2;
        if (Math.abs(position) >= trackWidth) {
            position = 0;
        }

        track.style.transform = `translateX(${position}px)`;
        animationId = requestAnimationFrame(animate);
    }

    function startAnimation() {
        if (!animationId) {
            animationId = requestAnimationFrame(animate);
        }
    }

    function stopAnimation() {
        if (animationId) {
            cancelAnimationFrame(animationId);
            animationId = null;
        }
    }

    track.style.willChange = 'transform';

    document.addEventListener('visibilitychange', function() {
        if (document.hidden) {
            stopAnimation();
        } else {
            startAnimation();
        }
    });

    track.addEventListener('mouseenter', stopAnimation);
    track.addEventListener('mouseleave', startAnimation);

    startAnimation();
}

function initModals() {
    const modal = document.getElementById('newsModal');
    if (!modal) return;

    const closeBtn = modal.querySelector('.close-btn');
    const posts = document.querySelectorAll('.telegram-post');

    function closeModal() {
        modal.classList.remove('active');
        document.body.style.overflow = '';

        const sliderTrack = document.getElementById('mediaSliderTrack');
        if (sliderTrack) {
            sliderTrack.innerHTML = '';
        }
    }

    closeBtn.addEventListener('click', closeModal);

    modal.addEventListener('click', (e) => {
        if (e.target === modal) {
            closeModal();
        }
    });

    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape' && modal.classList.contains('active')) {
            closeModal();
        }
    });

    posts.forEach(post => {
        const clickableElements = post.querySelectorAll('.post-media, .post-text-preview, .read-more-btn');

        clickableElements.forEach(element => {
            element.addEventListener('click', (e) => {
                e.stopPropagation();
                const postId = post.dataset.postId;
                const ownerId = post.dataset.ownerId;
                loadPostData(postId, ownerId, post);
                modal.classList.add('active');
                document.body.style.overflow = 'hidden';
            });
        });
    });
}

function initVideoPlayer() {
    const videoPlayer = document.getElementById('customVideoPlayer');
    const videoElement = document.getElementById('videoElement');

    if (!videoPlayer || !videoElement) return;

    window.openVideoPlayer = function(videoUrl, videoTitle = 'Видео') {
        console.log('Открытие видео:', videoUrl);

        videoElement.src = videoUrl;
        videoPlayer.classList.add('active');
        document.body.style.overflow = 'hidden';

        videoElement.play().catch(e => {
            console.log('Автовоспроизведение заблокировано:', e);
        });
    };

    function closeVideoPlayer() {
        videoPlayer.classList.remove('active');
        document.body.style.overflow = '';
        if (videoElement) {
            videoElement.pause();
            videoElement.currentTime = 0;
        }
    }

    videoPlayer.addEventListener('click', (e) => {
        if (e.target === videoPlayer) {
            closeVideoPlayer();
        }
    });

    document.addEventListener('keydown', (e) => {
        if (e.key === 'Escape' && videoPlayer.classList.contains('active')) {
            closeVideoPlayer();
        }
    });
}

function initFeedbackForm() {
    const feedbackForm = document.getElementById('feedbackForm');

    if (feedbackForm) {
        feedbackForm.addEventListener('submit', function(e) {
            e.preventDefault();

            const submitBtn = this.querySelector('.submit-btn');
            const originalText = submitBtn.innerHTML;

            submitBtn.innerHTML = '<span>Отправка...</span>';
            submitBtn.disabled = true;

            const formData = new FormData(this);

            fetch('/submit-feedback', {
                method: 'POST',
                body: formData
            })
            .then(response => {
                if (!response.ok) {
                    throw new Error('Ошибка сети');
                }
                return response.json();
            })
            .then(data => {
                if (data.success) {
                    showNotification(data.message, 'success');
                    feedbackForm.reset();
                } else {
                    showNotification(data.message, 'error');
                }
            })
            .catch(error => {
                console.error('Ошибка:', error);
                showNotification('Произошла ошибка при отправке формы. Пожалуйста, попробуйте еще раз.', 'error');
            })
            .finally(() => {
                submitBtn.innerHTML = originalText;
                submitBtn.disabled = false;
            });
        });

        const phoneInput = document.getElementById('userPhone');
        if (phoneInput) {
            phoneInput.addEventListener('input', function(e) {
                let value = e.target.value.replace(/\D/g, '');

                if (value.length > 0) {
                    if (value.length <= 3) {
                        value = value;
                    } else if (value.length <= 6) {
                        value = `(${value.slice(0,3)}) ${value.slice(3)}`;
                    } else if (value.length <= 8) {
                        value = `(${value.slice(0,3)}) ${value.slice(3,6)}-${value.slice(6)}`;
                    } else {
                        value = `(${value.slice(0,3)}) ${value.slice(3,6)}-${value.slice(6,8)}-${value.slice(8,10)}`;
                    }
                }

                e.target.value = value;
            });
        }

        const nameInput = document.getElementById('userName');
        if (nameInput) {
            nameInput.addEventListener('input', function(e) {
                this.value = this.value.replace(/[^a-zA-Zа-яА-ЯёЁ\s\-]/g, '');
            });
        }
    }
}

function openIframeVideo(videoUrl) {
    const iframePlayer = document.getElementById('iframeVideoPlayer');
    const videoIframe = document.getElementById('videoIframe');

    if (iframePlayer && videoIframe) {
        videoIframe.src = videoUrl;
        iframePlayer.classList.add('active');
        document.body.style.overflow = 'hidden';
    }
}

function closeIframeVideo() {
    const iframePlayer = document.getElementById('iframeVideoPlayer');
    const videoIframe = document.getElementById('videoIframe');

    if (iframePlayer && videoIframe) {
        iframePlayer.classList.remove('active');
        videoIframe.src = '';
        document.body.style.overflow = '';
    }
}

document.addEventListener('DOMContentLoaded', function() {
    const closeBtn = document.querySelector('.close-iframe-btn');
    const iframePlayer = document.getElementById('iframeVideoPlayer');

    if (closeBtn) {
        closeBtn.addEventListener('click', closeIframeVideo);
    }

    if (iframePlayer) {
        iframePlayer.addEventListener('click', function(e) {
            if (e.target === iframePlayer) {
                closeIframeVideo();
            }
        });
    }

    document.addEventListener('keydown', function(e) {
        if (e.key === 'Escape') {
            const iframePlayer = document.getElementById('iframeVideoPlayer');
            if (iframePlayer && iframePlayer.classList.contains('active')) {
                closeIframeVideo();
            }
        }
    });
});

window.loadPostData = function(postId, ownerId, postElement) {
    console.log('Загрузка данных поста:', postId, ownerId);

    const postText = postElement.querySelector('.post-text-preview').textContent;
    const postDate = postElement.querySelector('.post-date').textContent;
    const postViews = postElement.querySelector('.post-views').textContent;

    const mediaData = JSON.parse(postElement.dataset.media || '[]');
    const videoData = JSON.parse(postElement.dataset.videos || '[]');

    const postData = {
        date: postDate,
        views: postViews.replace('👁️ ', ''),
        text: postText,
        media: []
    };

    mediaData.forEach(mediaUrl => {
        if (mediaUrl) {
            postData.media.push({
                type: 'photo',
                url: mediaUrl
            });
        }
    });

    videoData.forEach(videoUrl => {
        if (videoUrl) {
            postData.media.push({
                type: 'video',
                embedUrl: videoUrl,
                title: 'Видео из VK'
            });
        }
    });

    const modalPostDate = document.getElementById('modalPostDate');
    const modalPostViews = document.getElementById('modalPostViews');
    const modalPostText = document.getElementById('modalPostText');
    const originalPostLink = document.getElementById('originalPostLink');

    if (modalPostDate) modalPostDate.textContent = postData.date;
    if (modalPostViews) modalPostViews.textContent = `👁️ ${postData.views}`;
    if (modalPostText) modalPostText.textContent = postData.text;
    if (originalPostLink) {
        originalPostLink.href = `https://vk.com/wall${ownerId}_${postId}`;
    }

    loadMediaToSlider(postData.media);
};

function loadMediaToSlider(media) {
    const sliderTrack = document.getElementById('mediaSliderTrack');
    const sliderIndicators = document.getElementById('sliderIndicators');
    if (!sliderTrack) return;

    sliderTrack.innerHTML = '';
    if (sliderIndicators) {
        sliderIndicators.innerHTML = '';
    }

    let currentSlide = 0;

    media.forEach((item, index) => {
        const slide = document.createElement('div');
        slide.className = 'slider-item';
        slide.style.flex = '0 0 100%';
        slide.style.display = 'flex';
        slide.style.justifyContent = 'center';
        slide.style.alignItems = 'center';
        slide.style.padding = '20px';
        slide.style.minHeight = '400px';

        if (item.type === 'photo') {
            const img = document.createElement('img');
            img.src = item.url;
            img.alt = `Фото ${index + 1}`;
            img.style.maxWidth = '100%';
            img.style.maxHeight = '400px';
            img.style.borderRadius = '10px';
            img.style.objectFit = 'contain';
            img.loading = 'lazy';
            slide.appendChild(img);
        } else if (item.type === 'video') {
            const videoContainer = document.createElement('div');
            videoContainer.style.width = '100%';
            videoContainer.style.maxWidth = '800px';
            videoContainer.style.height = '400px';
            videoContainer.style.textAlign = 'center';

            const iframe = document.createElement('iframe');
            iframe.src = item.embedUrl;
            iframe.width = '100%';
            iframe.height = '100%';
            iframe.frameBorder = '0';
            iframe.allowFullscreen = true;
            iframe.style.borderRadius = '10px';
            iframe.loading = 'lazy';

            videoContainer.appendChild(iframe);
            slide.appendChild(videoContainer);
        }

        sliderTrack.appendChild(slide);

        if (sliderIndicators) {
            const indicator = document.createElement('button');
            indicator.className = `slider-indicator ${index === 0 ? 'active' : ''}`;
            indicator.setAttribute('aria-label', `Перейти к слайду ${index + 1}`);
            indicator.addEventListener('click', () => {
                goToSlide(index);
            });
            sliderIndicators.appendChild(indicator);
        }
    });

    initSliderNavigation();
}

function initSliderNavigation() {
    const sliderTrack = document.getElementById('mediaSliderTrack');
    const sliderPrev = document.getElementById('sliderPrev');
    const sliderNext = document.getElementById('sliderNext');
    const indicators = document.querySelectorAll('.slider-indicator');

    if (!sliderTrack) return;

    let currentSlide = 0;
    const totalSlides = sliderTrack.children.length;

    function updateSlider() {
        sliderTrack.style.transform = `translateX(-${currentSlide * 100}%)`;

        indicators.forEach((indicator, index) => {
            indicator.classList.toggle('active', index === currentSlide);
        });
    }

    function goToSlide(index) {
        currentSlide = index;
        updateSlider();
    }

    function nextSlide() {
        currentSlide = (currentSlide + 1) % totalSlides;
        updateSlider();
    }

    function prevSlide() {
        currentSlide = (currentSlide - 1 + totalSlides) % totalSlides;
        updateSlider();
    }

    if (sliderNext) {
        sliderNext.addEventListener('click', nextSlide);
    }

    if (sliderPrev) {
        sliderPrev.addEventListener('click', prevSlide);
    }

    window.nextSlide = nextSlide;
    window.prevSlide = prevSlide;
    window.goToSlide = goToSlide;
}

document.addEventListener('click', function(e) {
    if (e.target.id === 'loadMorePosts') {
        loadMorePosts();
    }
});

function loadMorePosts() {
    console.log('Загрузка дополнительных новостей...');
    showNotification('Функция загрузки дополнительных новостей будет реализована в следующем обновлении', 'info');
}

function showNotification(message, type = 'info') {
    const notification = document.createElement('div');
    notification.className = `notification ${type}`;
    notification.setAttribute('role', 'alert');
    notification.setAttribute('aria-live', 'polite');
    notification.innerHTML = `
        <div class="notification-content">
            <span class="notification-message">${message}</span>
            <button class="notification-close" aria-label="Закрыть уведомление">&times;</button>
        </div>
    `;

    notification.style.cssText = `
        position: fixed;
        top: 20px;
        right: 20px;
        background: ${type === 'success' ? '#4CAF50' : type === 'error' ? '#f44336' : type === 'warning' ? '#ff9800' : '#2196F3'};
        color: white;
        padding: 15px 20px;
        border-radius: 8px;
        box-shadow: 0 4px 12px rgba(0,0,0,0.3);
        z-index: 10000;
        max-width: 400px;
        animation: slideInRight 0.3s ease;
    `;

    document.body.appendChild(notification);

    const autoClose = setTimeout(() => {
        if (notification.parentNode) {
            closeNotification(notification);
        }
    }, 5000);

    notification.querySelector('.notification-close').addEventListener('click', () => {
        clearTimeout(autoClose);
        closeNotification(notification);
    });

    function closeNotification(notif) {
        notif.style.animation = 'slideOutRight 0.3s ease';
        setTimeout(() => {
            if (notif.parentNode) {
                notif.remove();
            }
        }, 300);
    }
}

if (!document.querySelector('#notification-styles')) {
    const style = document.createElement('style');
    style.id = 'notification-styles';
    style.textContent = `
        @keyframes slideInRight {
            from {
                transform: translateX(100%);
                opacity: 0;
            }
            to {
                transform: translateX(0);
                opacity: 1;
            }
        }

        @keyframes slideOutRight {
            from {
                transform: translateX(0);
                opacity: 1;
            }
            to {
                transform: translateX(100%);
                opacity: 0;
            }
        }

        .notification-content {
            display: flex;
            align-items: center;
            justify-content: space-between;
        }

        .notification-message {
            margin-right: 15px;
            font-weight: 500;
        }

        .notification-close {
            background: none;
            border: none;
            color: white;
            font-size: 20px;
            cursor: pointer;
            padding: 0;
            width: 24px;
            height: 24px;
            display: flex;
            align-items: center;
            justify-content: center;
            border-radius: 50%;
            transition: background-color 0.2s;
        }

        .notification-close:hover {
            background: rgba(255, 255, 255, 0.2);
        }
    `;
    document.head.appendChild(style);
}

let scrollTimeout;
window.addEventListener('scroll', function() {
    if (!scrollTimeout) {
        scrollTimeout = setTimeout(function() {
            scrollTimeout = null;
        }, 100);
    }
}, { passive: true });

function preloadCriticalResources() {
    const criticalImages = [
        '/static/images/form-icon.png',
        '/static/images/telegram-btn.jpg',
        '/static/images/vk-btn.jpg'
    ];

    criticalImages.forEach(src => {
        const link = document.createElement('link');
        link.rel = 'preload';
        link.href = src;
        link.as = 'image';
        document.head.appendChild(link);
    });
}

window.addEventListener('load', preloadCriticalResources);