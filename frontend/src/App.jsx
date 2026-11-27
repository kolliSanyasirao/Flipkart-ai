import React, { useState, useEffect } from 'react';
import { supabase } from './supabase';
import Auth from './components/Auth';
import Navbar from './components/Navbar';

import {
  Search, Link2, Sparkles, AlertTriangle, CheckCircle,
  BarChart2, ShieldCheck, Heart, ArrowRight,
  Image as ImageIcon, Upload, X, ExternalLink
} from 'lucide-react';

// Remove URL fragments and trailing slashes before comparing product URLs.
const getCanonicalUrl = (url) => {
  if (!url) return '';

  try {
    const parsed = new URL(url);
    parsed.hash = '';
    return parsed.href.replace(/\/$/, '');
  } catch {
    return String(url).split('#')[0].replace(/\/$/, '');
  }
};

// Filter malformed product entries and remove duplicate URLs.
const getUsableProducts = (products = []) => {
  const validProducts = products.filter((product) => {
    const name = String(product.name || '').trim();

    const hasUsefulName =
      name.length > 3 &&
      !/^\(?[\d,.]+[kKmM]?\)?$/.test(name);

    return hasUsefulName &&
      (product.url || product.image || product.price != null);
  });

  return validProducts.filter((product, index, list) => {
    if (!product.url) return true;

    const currentUrl = getCanonicalUrl(product.url);

    return list.findIndex(
      (item) => getCanonicalUrl(item.url) === currentUrl
    ) === index;
  });
};

export default function App() {
  // ==========================================
  // 1. AUTHENTICATION
  // ==========================================

  const [session, setSession] = useState(null);
  const [authLoading, setAuthLoading] = useState(true);

  useEffect(() => {
    let mounted = true;

    const checkSession = async () => {
      const { data, error } = await supabase.auth.getSession();

      if (error) console.error('Session error:', error.message);

      if (mounted) {
        setSession(data?.session ?? null);
        setAuthLoading(false);
      }
    };

    checkSession();

    const {
      data: { subscription }
    } = supabase.auth.onAuthStateChange((_event, newSession) => {
      if (mounted) setSession(newSession);
    });

    return () => {
      mounted = false;
      subscription.unsubscribe();
    };
  }, []);

  const handleLogout = async () => {
    const { error } = await supabase.auth.signOut();
    if (error) alert(error.message);
  };

  // ==========================================
  // 2. STATES
  // ==========================================

  const [activeTab, setActiveTab] = useState('search');
  const [searchQuery, setSearchQuery] = useState('');
  const [urlInput, setUrlInput] = useState('');

  const [searchResults, setSearchResults] = useState([]);
  const [analysisResult, setAnalysisResult] = useState(null);
  const [currentProductUrl, setCurrentProductUrl] = useState('');
  const [savingAnalysis, setSavingAnalysis] = useState(false);

  const [isLoading, setIsLoading] = useState(false);
  const [loadingStep, setLoadingStep] = useState('');

  const [imageFile, setImageFile] = useState(null);
  const [imagePreview, setImagePreview] = useState('');
  const [productTitle, setProductTitle] = useState('');
  const [imageAnalysis, setImageAnalysis] = useState(null);
  const [imageLoading, setImageLoading] = useState(false);

  const [relatedProducts, setRelatedProducts] = useState([]);
  const [identifiedProduct, setIdentifiedProduct] = useState('');
  const [searchError, setSearchError] = useState('');

  const [comparisonResult, setComparisonResult] = useState(null);
  const [comparisonLoading, setComparisonLoading] = useState(false);
  const [comparisonError, setComparisonError] = useState('');


  const API_BASE = import.meta.env.VITE_API_BASE_URL || (
    window.location.hostname === 'localhost' ||
    window.location.hostname === '127.0.0.1'
      ? 'http://127.0.0.1:8000'
      : ''
         );
  // ==========================================
  // 3. MULTI-PLATFORM PRICE COMPARISON
  // ==========================================

  const handleComparePrices = async (query) => {
    const productQuery = String(query || '').trim();

    if (!productQuery) {
      setComparisonError('Product name is missing. Please enter a product name.');
      return;
    }

    setComparisonLoading(true);
    setComparisonResult(null);
    setComparisonError('');

    try {
      const response = await fetch(
        `${API_BASE}/api/compare-prices?q=${encodeURIComponent(productQuery)}`
      );

      const data = await response.json();

      if (!response.ok || data.status !== 'success') {
        throw new Error(
          data.detail || data.message || 'Price comparison failed.'
        );
      }

      setComparisonResult(data);
    } catch (error) {
      console.error('Price comparison error:', error);
      setComparisonError(error.message || 'Could not compare prices.');
    } finally {
      setComparisonLoading(false);
    }
  };

  // ==========================================
  // 4. IMAGE UPLOAD
  // ==========================================

  const handleImageSelect = (e) => {
    const file = e.target.files?.[0];
    if (!file) return;

    const allowedTypes = ['image/jpeg', 'image/png', 'image/webp'];

    if (!allowedTypes.includes(file.type)) {
      alert('Please upload a JPG, PNG, or WEBP image.');
      e.target.value = '';
      return;
    }

    if (file.size > 10 * 1024 * 1024) {
      alert('Image size must be less than 10 MB.');
      e.target.value = '';
      return;
    }

    setImageFile(file);
    setImagePreview(URL.createObjectURL(file));
    setImageAnalysis(null);
    setRelatedProducts([]);
    setIdentifiedProduct('');
    setSearchError('');

    // Clear previous price comparison when a new image is selected.
    setComparisonResult(null);
    setComparisonError('');
  };

  const handleImageAnalysis = async () => {
    if (!imageFile) {
      alert('Please select a product image first.');
      return;
    }

    setImageLoading(true);
    setImageAnalysis(null);
    setRelatedProducts([]);
    setIdentifiedProduct('');
    setSearchError('');

    setComparisonResult(null);
    setComparisonError('');

    try {
      const formData = new FormData();
      formData.append('image', imageFile);
      formData.append('product_title', productTitle);

      const response = await fetch(`${API_BASE}/api/analyze-image`, {
        method: 'POST',
        body: formData
      });

      const data = await response.json();

      if (!response.ok || data.status !== 'success') {
        throw new Error(
          data.detail || data.message || 'Image analysis failed.'
        );
      }

      setImageAnalysis(data.image_analysis || {});

      const detectedName = String(
        data.identified_product || productTitle || ''
      ).trim();

      setIdentifiedProduct(detectedName);

      setRelatedProducts(
        Array.isArray(data.related_products)
          ? data.related_products
          : Array.isArray(data.similar_products)
            ? data.similar_products
            : []
      );

      setSearchError(data.search_error || '');

      // AUTOMATIC PRICE COMPARISON AFTER IMAGE IDENTIFICATION
      if (detectedName) {
        await handleComparePrices(detectedName);
      } else {
        setComparisonError(
          'Product name could not be identified. Enter the product name manually and try again.'
        );
      }

    } catch (error) {
      console.error('Image analysis error:', error);
      setSearchError(error.message || 'Could not analyze image.');
      alert(error.message || 'Could not analyze the uploaded image.');
    } finally {
      setImageLoading(false);
    }
  };

  const clearUploadedImage = () => {
    if (imagePreview) URL.revokeObjectURL(imagePreview);

    setImageFile(null);
    setImagePreview('');
    setImageAnalysis(null);
    setProductTitle('');
    setRelatedProducts([]);
    setIdentifiedProduct('');
    setSearchError('');

    setComparisonResult(null);
    setComparisonError('');

    const fileInput = document.getElementById('product-image-input');
    if (fileInput) fileInput.value = '';
  };

  useEffect(() => {
    return () => {
      if (imagePreview) URL.revokeObjectURL(imagePreview);
    };
  }, [imagePreview]);

  // ==========================================
  // 5. SAVE ANALYSIS
  // ==========================================

  const handleSaveAnalysis = async () => {
    if (!analysisResult) {
      alert('No analysis available to save.');
      return;
    }

    if (!session?.user?.id) {
      alert('Please log in before saving an analysis.');
      return;
    }

    setSavingAnalysis(true);

    try {
      const { error } = await supabase
        .from('product_analyses')
        .insert({
          user_id: session.user.id,
          product_name: analysisResult?.product_details?.name || 'Unknown Product',
          product_url: currentProductUrl || '',
          product_price: String(analysisResult?.product_details?.price || 'N/A'),
          analysis_data: analysisResult
        });

      if (error) throw error;
      alert('Product analysis saved successfully!');
    } catch (error) {
      console.error('Save analysis error:', error);
      alert('Could not save analysis: ' + error.message);
    } finally {
      setSavingAnalysis(false);
    }
  };

  // ==========================================
  // 6. NORMAL PRODUCT SEARCH
  // ==========================================

  const handleSearch = async (e) => {
    e.preventDefault();
    if (!searchQuery.trim()) return;

    setIsLoading(true);
    setLoadingStep('Searching products on Flipkart...');
    setSearchResults([]);
    setAnalysisResult(null);
    setComparisonResult(null);
    setComparisonError('');

    try {
      const res = await fetch(
        `${API_BASE}/api/search?q=${encodeURIComponent(searchQuery)}`
      );

      const data = await res.json();

      if (!res.ok) throw new Error(data.detail || 'Search failed.');

      if (data.status === 'success') {
        setSearchResults(data.results || []);
      } else {
        alert(data.message || 'Search failed.');
      }
    } catch (err) {
      console.error('Product search error:', err);
      alert(
        err.message ||
        'Could not connect to the backend. Please verify that FastAPI is running.'
      );
    } finally {
      setIsLoading(false);
      setLoadingStep('');
    }
  };

  // ==========================================
  // 7. MASTER AI ANALYSIS
  // ==========================================

  const triggerAnalysis = async (url) => {
    if (!url || !url.trim()) {
      alert('Please provide a valid product URL.');
      return;
    }

    setCurrentProductUrl(url);
    setIsLoading(true);
    setAnalysisResult(null);
    setLoadingStep('Phase 1: Scraping product specifications and images...');

    const timers = [
      setTimeout(() => setLoadingStep(
        'Phase 2: Checking image aesthetics with OpenAI CLIP...'
      ), 4000),
      setTimeout(() => setLoadingStep(
        'Phase 3: Forecasting price trends using Meta Prophet...'
      ), 8000),
      setTimeout(() => setLoadingStep(
        'Phase 4: Collecting customer reviews from Flipkart...'
      ), 12000),
      setTimeout(() => setLoadingStep(
        'Phase 5: Compiling final report using Llama 3.1 & RoBERTa...'
      ), 16000)
    ];

    try {
      const payload = {
        product_url: url,
        products_list: searchResults?.length > 0 ? searchResults : null
      };

      const res = await fetch(`${API_BASE}/api/analyze`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload)
      });

      const data = await res.json();

      if (res.ok && data.status === 'success') {
        setAnalysisResult(data);
        setSearchResults([]);
      } else {
        throw new Error(data.detail || 'Analysis failed.');
      }
    } catch (err) {
      console.error('Analysis error:', err);
      alert(
        err.message ||
        'Analysis crashed. Please check that model services are active.'
      );
    } finally {
      timers.forEach(clearTimeout);
      setIsLoading(false);
      setLoadingStep('');
    }
  };

  // ==========================================
  // 8. PRICE CHART
  // ==========================================

  const renderSVGChart = (history, forecast) => {
    if (!history?.length || !forecast?.length) return null;

    const histPoints = history.slice(-20);
    const forePoints = forecast;

    const allPrices = [
      ...histPoints.map((p) => Number(p.y)),
      ...forePoints.map((p) => Number(p.yhat))
    ].filter(Number.isFinite);

    if (!allPrices.length) return null;

    const minPrice = Math.min(...allPrices) * 0.98;
    const maxPrice = Math.max(...allPrices) * 1.02;
    const priceRange = maxPrice - minPrice || 1;

    const width = 600;
    const height = 200;
    const padding = 30;

    const getX = (index, total) =>
      padding + (index / Math.max(total - 1, 1)) * (width - 2 * padding);

    const getY = (price) =>
      height - padding -
      ((price - minPrice) / priceRange) * (height - 2 * padding);

    let histPath = '';

    histPoints.forEach((p, idx) => {
      histPath += `${idx === 0 ? 'M' : 'L'} ${getX(idx, histPoints.length)} ${getY(Number(p.y))} `;
    });

    const lastHistX = getX(histPoints.length - 1, histPoints.length);
    const lastHistY = getY(Number(histPoints[histPoints.length - 1].y));

    let forePath = `M ${lastHistX} ${lastHistY} `;

    forePoints.forEach((p, idx) => {
      const x = lastHistX + getX(idx, forePoints.length) - padding;
      forePath += `L ${x} ${getY(Number(p.yhat))} `;
    });

    return (
      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="w-full h-auto bg-dark-bg/50 rounded-xl p-2 border border-white/5"
      >
        <line x1={padding} y1={padding} x2={width - padding} y2={padding}
          stroke="rgba(255,255,255,0.05)" />
        <line x1={padding} y1={height / 2} x2={width - padding} y2={height / 2}
          stroke="rgba(255,255,255,0.05)" />
        <line x1={padding} y1={height - padding} x2={width - padding}
          y2={height - padding} stroke="rgba(255,255,255,0.08)" />

        <path d={histPath} fill="none" stroke="#8b5cf6" strokeWidth="3" />
        <path d={forePath} fill="none" stroke="#ec4899" strokeWidth="3"
          strokeDasharray="5,5" />
      </svg>
    );
  };

  // ==========================================
  // 9. LOADING / LOGIN
  // ==========================================

  if (authLoading) {
    return (
      <div className="min-h-screen bg-dark-bg text-white flex items-center justify-center">
        <div className="text-center">
          <div className="animate-spin rounded-full h-10 w-10 border-t-2 border-b-2 border-accent-violet mx-auto mb-4" />
          <p className="text-gray-300">Checking your login...</p>
        </div>
      </div>
    );
  }

  if (!session) return <Auth />;

  const username =
    session.user.user_metadata?.username ||
    session.user.email?.split('@')[0] ||
    'User';

  // ==========================================
  // 10. PLATFORM-WISE PRICE SUMMARY
  // ==========================================

  const comparisonPlatformSummary = (comparisonResult?.platforms || []).map(
    (platform) => {
      const products = getUsableProducts(platform.products || []);

      const pricedProducts = products.filter(
        (product) =>
          product.price != null &&
          Number.isFinite(Number(product.price)) &&
          Number(product.price) > 0
      );

      const lowestProduct = pricedProducts.reduce((lowest, product) => {
        if (!lowest || Number(product.price) < Number(lowest.price)) {
          return product;
        }
        return lowest;
      }, null);

      return {
        platform: platform.platform,
        status: platform.status,
        productCount: products.length,
        lowestPrice: lowestProduct ? Number(lowestProduct.price) : null,
        lowestProduct
      };
    }
  );

  const overallPlatformLowest = comparisonPlatformSummary
    .filter((item) => item.lowestPrice != null)
    .reduce((lowest, item) => {
      if (!lowest || item.lowestPrice < lowest.lowestPrice) return item;
      return lowest;
    }, null);

  // ==========================================
  // 11. DASHBOARD
  // ==========================================

  return (
    <div className="min-h-screen bg-dark-bg text-gray-100 flex flex-col">
      <Navbar />

      <div className="flex justify-end items-center gap-4 px-6 py-3 border-b border-white/5">
        <div className="text-right">
          <p className="text-sm font-semibold text-white">{username}</p>
          <p className="text-xs text-gray-400">{session.user.email}</p>
        </div>

        <button onClick={handleLogout}
          className="bg-red-500/10 hover:bg-red-500/20 text-red-400 border border-red-500/20 px-4 py-2 rounded-lg text-sm font-semibold">
          Logout
        </button>
      </div>

      <main className="flex-1 max-w-7xl w-full mx-auto px-6 py-12">

        {/* HEADER */}

        <div className="text-center mb-12">
          <h1 className="text-4xl md:text-5xl font-extrabold bg-gradient-to-r from-white via-violet-300 to-violet-500 bg-clip-text text-transparent">
            Hi, {username}
          </h1>
          <p className="text-gray-400 mt-3 text-lg max-w-2xl mx-auto">
            Search products, compare prices across shopping platforms, or upload
            a product image to analyze image quality, customer sentiment, and price trends.
          </p>
        </div>

        {/* SEARCH / URL / IMAGE INPUT */}

        <div className="max-w-3xl mx-auto bg-dark-card/60 backdrop-blur-md rounded-2xl p-6 border border-white/5 shadow-2xl mb-12">

          <div className="flex flex-wrap gap-3 mb-6 border-b border-white/5 pb-4">
            {[
              { id: 'search', label: 'Search Products', icon: Search },
              { id: 'url', label: 'Paste Product URL', icon: Link2 },
              { id: 'image', label: 'Upload Image', icon: ImageIcon }
            ].map((tab) => {
              const Icon = tab.icon;

              return (
                <button
                  key={tab.id}
                  onClick={() => {
                    setActiveTab(tab.id);
                    setAnalysisResult(null);
                    if (tab.id !== 'search') {
                      setSearchResults([]);
                      if (tab.id === 'url') {
                        setComparisonResult(null);
                        setComparisonError('');
                      }
                    }
                  }}
                  className={`flex items-center gap-2 px-4 py-2 rounded-lg text-sm font-semibold transition ${
                    activeTab === tab.id
                      ? 'bg-accent-violet/20 text-accent-violet border border-accent-violet/30'
                      : 'text-gray-400 hover:text-white'
                  }`}
                >
                  <Icon className="w-4 h-4" />
                  {tab.label}
                </button>
              );
            })}
          </div>

          {/* SEARCH TAB */}

          {activeTab === 'search' && (
            <form onSubmit={handleSearch} className="flex flex-col sm:flex-row gap-2">
              <input
                value={searchQuery}
                onChange={(e) => {
                  setSearchQuery(e.target.value);
                  setComparisonResult(null);
                  setComparisonError('');
                }}
                placeholder="e.g. bag, headphones, laptop"
                className="flex-1 bg-dark-bg/80 border border-white/10 rounded-xl px-4 py-3 text-sm focus:outline-none focus:border-accent-violet"
              />

              <button type="submit" disabled={isLoading}
                className="bg-accent-violet hover:bg-accent-violet/90 text-white font-bold text-sm px-6 py-3 rounded-xl flex items-center justify-center gap-2 disabled:opacity-50">
                Search <Search className="w-4 h-4" />
              </button>
            </form>
          )}

          {/* URL TAB */}

          {activeTab === 'url' && (
            <div className="flex flex-col sm:flex-row gap-2">
              <input
                value={urlInput}
                onChange={(e) => setUrlInput(e.target.value)}
                placeholder="Paste Flipkart product detail page URL here..."
                className="flex-1 bg-dark-bg/80 border border-white/10 rounded-xl px-4 py-3 text-sm focus:outline-none focus:border-accent-violet"
              />

              <button onClick={() => triggerAnalysis(urlInput)} disabled={isLoading}
                className="bg-accent-violet hover:bg-accent-violet/90 text-white font-bold text-sm px-6 py-3 rounded-xl flex items-center justify-center gap-2 disabled:opacity-50">
                Analyze <Sparkles className="w-4 h-4" />
              </button>
            </div>
          )}

          {/* IMAGE TAB */}

          {activeTab === 'image' && (
            <div className="space-y-5">
              <div>
                <h3 className="text-lg font-bold text-white mb-2">
                  AI Product Image Analysis
                </h3>
                <p className="text-sm text-gray-400">
                  Upload a product image to identify it, find possible brand matches
                  and visually similar products, check image quality, and automatically
                  compare prices across shopping platforms.
                </p>
              </div>

              <div>
                <label className="block text-sm font-semibold text-gray-300 mb-2">
                  Product Name (Optional)
                </label>
                <input
                  value={productTitle}
                  onChange={(e) => setProductTitle(e.target.value)}
                  placeholder="Enter product name if you know it"
                  className="w-full bg-dark-bg border border-white/10 rounded-xl px-4 py-3 text-sm text-white focus:outline-none focus:border-accent-violet"
                />
              </div>

              <div className="border-2 border-dashed border-white/10 hover:border-accent-violet/50 rounded-2xl p-6 text-center">
                <Upload className="w-10 h-10 text-accent-violet mx-auto mb-3" />
                <p className="text-sm font-semibold text-gray-200 mb-2">
                  Select your product image
                </p>
                <p className="text-xs text-gray-500 mb-4">
                  JPG, PNG or WEBP · Maximum 10 MB
                </p>
                <input
                  id="product-image-input"
                  type="file"
                  accept="image/jpeg,image/png,image/webp"
                  onChange={handleImageSelect}
                  className="w-full text-sm text-gray-400 file:mr-4 file:py-2 file:px-4 file:rounded-lg file:border-0 file:bg-violet-600 file:text-white file:font-semibold"
                />
              </div>

              {imagePreview && (
                <div className="bg-dark-bg/50 border border-white/10 rounded-xl p-4">
                  <div className="flex justify-between items-center mb-3">
                    <p className="text-sm font-semibold text-gray-300">Image Preview</p>
                    <button type="button" onClick={clearUploadedImage}
                      className="text-red-400 hover:text-red-300 flex items-center gap-1 text-xs">
                      <X className="w-4 h-4" /> Remove
                    </button>
                  </div>

                  <img src={imagePreview} alt="Uploaded product preview"
                    className="max-h-72 mx-auto object-contain rounded-xl" />

                  <p className="text-xs text-gray-500 text-center mt-3">
                    {imageFile?.name} · {((imageFile?.size || 0) / (1024 * 1024)).toFixed(2)} MB
                  </p>
                </div>
              )}

              <button type="button" onClick={handleImageAnalysis}
                disabled={!imageFile || imageLoading || comparisonLoading}
                className="w-full bg-accent-violet hover:bg-accent-violet/90 disabled:opacity-50 text-white font-bold py-3 rounded-xl flex items-center justify-center gap-2">
                {imageLoading || comparisonLoading ? (
                  <>
                    <span className="animate-spin rounded-full h-5 w-5 border-2 border-white border-t-transparent" />
                    Identifying Product and Comparing Prices...
                  </>
                ) : (
                  <>
                    <Sparkles className="w-5 h-5" />
                    Identify Product, Find Similar Products and Compare Prices
                  </>
                )}
              </button>

              {(imageLoading || comparisonLoading) && (
                <p className="text-xs text-gray-400 text-center">
                  AI is identifying your product and checking available shopping platforms.
                  Please wait...
                </p>
              )}
            </div>
          )}
        </div>

        {/* IMAGE ANALYSIS RESULTS */}

        {activeTab === 'image' && identifiedProduct && (
          <div className="max-w-4xl mx-auto mb-8 bg-accent-violet/10 border border-accent-violet/30 rounded-2xl p-6">
            <div className="flex items-center gap-3">
              <div className="bg-accent-violet/20 p-3 rounded-xl">
                <Sparkles className="w-6 h-6 text-accent-violet" />
              </div>
              <div>
                <p className="text-xs text-gray-400 uppercase tracking-wider font-bold">
                  AI Identified Product
                </p>
                <h2 className="text-xl font-bold text-white mt-1">
                  {identifiedProduct}
                </h2>
                <p className="text-xs text-green-300 mt-2">
                  Product identification completed. Price comparison started automatically.
                </p>
              </div>
            </div>
          </div>
        )}

        {/* POSSIBLE BRAND / TEXT MATCHES */}

        {activeTab === 'image' && imageAnalysis &&
          Array.isArray(imageAnalysis.same_brand_products) &&
          imageAnalysis.same_brand_products.length > 0 && (
            <div className="mb-10">
              <div className="mb-5">
                <h2 className="text-2xl font-bold text-white">
                  Possible Brand or Text Matches
                </h2>
                <p className="text-sm text-amber-300 mt-1">
                  Possible matches based on extracted text. Brand identity is not verified.
                </p>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-5">
                {imageAnalysis.same_brand_products.map((prod, idx) => (
                  <div key={prod.url || idx}
                    className="bg-dark-card/70 border border-amber-500/20 rounded-2xl p-4 flex flex-col">
                    <div className="aspect-square bg-dark-bg rounded-xl mb-4 flex items-center justify-center overflow-hidden p-3">
                      {prod.image ? (
                        <img src={prod.image} alt={prod.name || 'Product'}
                          loading="lazy" className="w-full h-full object-contain" />
                      ) : (
                        <ImageIcon className="w-10 h-10 text-gray-500" />
                      )}
                    </div>
                    <h3 className="text-sm text-gray-200 font-semibold line-clamp-3">
                      {prod.name || 'Product'}
                    </h3>
                    <p className="text-accent-cyan font-bold text-lg mt-2">
                      {prod.price != null ? `₹${prod.price}` : 'Price unavailable'}
                    </p>
                    <span className="text-[11px] text-amber-300 mt-2">
                      Possible text match · Unverified
                    </span>
                    {prod.url && (
                      <a href={prod.url} target="_blank" rel="noopener noreferrer"
                        className="mt-4 text-center bg-violet-600 hover:bg-violet-700 text-white text-xs font-bold py-3 rounded-xl">
                        View Product <ExternalLink className="w-3 h-3 inline ml-1" />
                      </a>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

        {/* VISUALLY SIMILAR PRODUCTS */}

        {activeTab === 'image' && imageAnalysis &&
          Array.isArray(imageAnalysis.similar_products) &&
          imageAnalysis.similar_products.length > 0 && (
            <div className="mb-10">
              <div className="mb-5">
                <h2 className="text-2xl font-bold text-white">
                  Visually Similar Products
                </h2>
                <p className="text-sm text-gray-400 mt-1">
                  Products ranked by visual similarity. These may be from different brands.
                </p>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-5">
                {imageAnalysis.similar_products.map((prod, idx) => (
                  <div key={prod.url || idx}
                    className="bg-dark-card/70 border border-white/10 rounded-2xl p-4 flex flex-col">
                    <div className="aspect-square bg-dark-bg rounded-xl mb-4 flex items-center justify-center overflow-hidden p-3">
                      {prod.image ? (
                        <img src={prod.image} alt={prod.name || 'Similar product'}
                          loading="lazy" className="w-full h-full object-contain" />
                      ) : (
                        <ImageIcon className="w-10 h-10 text-gray-500" />
                      )}
                    </div>
                    <h3 className="text-sm text-gray-200 font-semibold line-clamp-3">
                      {prod.name || 'Similar product'}
                    </h3>
                    <p className="text-accent-cyan font-bold text-lg mt-2">
                      {prod.price != null ? `₹${prod.price}` : 'Price unavailable'}
                    </p>
                    <span className="text-[11px] text-violet-300 mt-2">
                      Visual similarity · Not an exact-match guarantee
                    </span>
                    {prod.url && (
                      <a href={prod.url} target="_blank" rel="noopener noreferrer"
                        className="mt-4 text-center bg-violet-600 hover:bg-violet-700 text-white text-xs font-bold py-3 rounded-xl">
                        View Product <ExternalLink className="w-3 h-3 inline ml-1" />
                      </a>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

        {/* OLD BACKEND RELATED PRODUCTS FALLBACK */}

        {activeTab === 'image' && imageAnalysis &&
          (!Array.isArray(imageAnalysis.similar_products) ||
            imageAnalysis.similar_products.length === 0) &&
          relatedProducts.length > 0 && (
            <div className="mb-10">
              <h2 className="text-2xl font-bold text-white mb-5">Related Products</h2>
              <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-5">
                {relatedProducts.map((prod, idx) => (
                  <div key={prod.url || idx}
                    className="bg-dark-card/70 border border-white/10 rounded-2xl p-4">
                    <div className="aspect-square bg-dark-bg rounded-xl mb-4 flex items-center justify-center overflow-hidden p-3">
                      {prod.image ? (
                        <img src={prod.image} alt={prod.name || 'Related product'}
                          className="w-full h-full object-contain" />
                      ) : (
                        <ImageIcon className="w-10 h-10 text-gray-500" />
                      )}
                    </div>
                    <h3 className="text-sm font-semibold text-gray-200 line-clamp-3">
                      {prod.name || 'Related product'}
                    </h3>
                    <p className="text-accent-cyan font-bold mt-2">
                      {prod.price != null ? `₹${prod.price}` : 'Price unavailable'}
                    </p>
                    {prod.url && (
                      <a href={prod.url} target="_blank" rel="noopener noreferrer"
                        className="block mt-4 text-center bg-violet-600 hover:bg-violet-700 text-white text-xs font-bold py-3 rounded-xl">
                        View Product
                      </a>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

        {/* IMAGE SEARCH NO RESULTS */}

        {activeTab === 'image' && !imageLoading && imageAnalysis &&
          relatedProducts.length === 0 &&
          (!Array.isArray(imageAnalysis.similar_products) ||
            imageAnalysis.similar_products.length === 0) &&
          (!Array.isArray(imageAnalysis.same_brand_products) ||
            imageAnalysis.same_brand_products.length === 0) && (
            <div className="max-w-4xl mx-auto mb-10 bg-amber-500/10 border border-amber-500/20 rounded-xl p-5">
              <div className="flex items-start gap-3">
                <AlertTriangle className="w-5 h-5 text-amber-400 shrink-0 mt-1" />
                <div>
                  <h3 className="font-bold text-amber-300">
                    No Related Products Found
                  </h3>
                  <p className="text-sm text-gray-300 mt-2">
                    {searchError ||
                      'The image was analyzed, but no related products were returned.'}
                  </p>
                  <p className="text-xs text-gray-400 mt-2">
                    Try entering the product name manually and analyze again.
                  </p>
                </div>
              </div>
            </div>
          )}

        {/* IMAGE QUALITY ANALYSIS */}

        {imageAnalysis && activeTab === 'image' && (
          <div className="max-w-4xl mx-auto mb-12 bg-dark-card/60 border border-white/10 rounded-2xl p-6 shadow-xl">
            <div className="flex items-center gap-3 mb-6">
              <div className="bg-accent-violet/20 p-3 rounded-xl">
                <Sparkles className="w-6 h-6 text-accent-violet" />
              </div>
              <div>
                <h2 className="text-xl font-bold text-white">
                  AI Image Quality Analysis
                </h2>
                <p className="text-xs text-gray-400">
                  Computer Vision Analysis Results
                </p>
              </div>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
              <div className="bg-dark-bg/50 border border-white/5 rounded-xl p-6 text-center">
                <p className="text-sm text-gray-400">Overall Image Score</p>
                <p className="text-5xl font-black text-accent-cyan mt-3">
                  {imageAnalysis.overall_score ?? 'N/A'}
                </p>
                <p className="text-sm text-accent-violet mt-3 font-semibold">
                  {imageAnalysis.status ?? 'Analyzed'}
                </p>
              </div>

              <div className="bg-dark-bg/50 border border-white/5 rounded-xl p-5 space-y-4">
                <h3 className="font-bold text-gray-200">Image Details</h3>
                {[
                  ['Width', imageAnalysis.width != null ? `${imageAnalysis.width} px` : 'N/A'],
                  ['Height', imageAnalysis.height != null ? `${imageAnalysis.height} px` : 'N/A'],
                  ['Sharpness', imageAnalysis.sharpness_score ?? imageAnalysis.blur_metric ?? 'N/A'],
                  ['CLIP Score', imageAnalysis.clip_aesthetic_score ?? 'N/A'],
                  ['Consistency Score', imageAnalysis.consistency_score ?? 'N/A'],
                  ['Consistency Status', imageAnalysis.consistency_status ?? 'N/A']
                ].map(([label, value]) => (
                  <div key={label} className="flex justify-between gap-3 text-sm">
                    <span className="text-gray-400">{label}</span>
                    <span className="text-white font-semibold">{value}</span>
                  </div>
                ))}
              </div>
            </div>

            <div className="mt-6 space-y-5">
              {[
                { label: 'CLIP Aesthetic Score', value: imageAnalysis.clip_aesthetic_score },
                { label: 'Consistency Score', value: imageAnalysis.consistency_score }
              ].map((item) => {
                const score = Number(item.value);
                const valid = Number.isFinite(score);

                return (
                  <div key={item.label}>
                    <div className="flex justify-between text-xs font-semibold text-gray-400 mb-2">
                      <span>{item.label}</span>
                      <span>{valid ? `${score}/100` : 'N/A'}</span>
                    </div>
                    <div className="w-full h-2 bg-dark-bg rounded-full overflow-hidden">
                      <div className="h-full bg-accent-violet rounded-full"
                        style={{ width: `${Math.max(0, Math.min(100, valid ? score : 0))}%` }} />
                    </div>
                  </div>
                );
              })}
            </div>

            <div className="mt-6 bg-accent-violet/10 border border-accent-violet/20 rounded-xl p-4">
              <p className="text-sm text-gray-300">
                <strong className="text-white">Analysis complete:</strong>{' '}
                Your uploaded image has been processed by the computer vision model.
                The scores provide an indication of image quality and product-description consistency.
              </p>
            </div>
          </div>
        )}

        {/* GENERAL AI LOADING */}

        {isLoading && (
          <div className="max-w-2xl mx-auto bg-dark-card/40 border border-white/5 rounded-2xl p-6 text-center shadow-xl mb-12">
            <div className="animate-spin rounded-full h-10 w-10 border-t-2 border-b-2 border-accent-violet mx-auto mb-4" />
            <p className="text-sm font-medium text-gray-300 animate-pulse">
              {loadingStep}
            </p>
            <span className="text-xs text-gray-500 mt-2 block">
              AI models are running. Please wait...
            </span>
          </div>
        )}

        {/* ==========================================
            MULTI-PLATFORM PRICE COMPARISON
        ========================================== */}

        {(activeTab === 'search' || activeTab === 'image') && (
          <div className="mb-12">

            <div className="flex justify-center mb-6">
              <button
                onClick={() =>
                  handleComparePrices(
                    activeTab === 'image'
                      ? (identifiedProduct || productTitle)
                      : searchQuery
                  )
                }
                disabled={
                  !(activeTab === 'image'
                    ? (identifiedProduct || productTitle).trim()
                    : searchQuery.trim()) ||
                  comparisonLoading ||
                  imageLoading ||
                  isLoading
                }
                className="bg-gradient-to-r from-violet-600 to-purple-600 hover:from-violet-700 hover:to-purple-700 disabled:opacity-50 text-white font-bold px-7 py-3 rounded-xl flex items-center gap-2 shadow-lg"
              >
                {comparisonLoading ? (
                  <>
                    <span className="animate-spin rounded-full h-4 w-4 border-2 border-white border-t-transparent" />
                    Comparing Platforms...
                  </>
                ) : (
                  <>
                    <BarChart2 className="w-5 h-5" />
                    {activeTab === 'image'
                      ? 'Compare Identified Product Prices'
                      : 'Compare Prices Across Platforms'}
                  </>
                )}
              </button>
            </div>

            {comparisonLoading && (
              <div className="text-center text-gray-400 text-sm mb-6">
                Searching Flipkart, Amazon, Myntra, Meesho and AJIO...
              </div>
            )}

            {comparisonError && (
              <div className="bg-red-500/10 border border-red-500/20 rounded-xl p-4 text-red-300 text-sm mb-6">
                {comparisonError}
              </div>
            )}

            {comparisonResult && (
              <div className="bg-dark-card/60 border border-white/10 rounded-2xl p-6">

                <div className="mb-6">
                  <h2 className="text-2xl font-bold text-white">
                    Multi-Platform Price Comparison
                  </h2>
                  <p className="text-sm text-gray-400 mt-2">
                    Search results for: {comparisonResult.query}
                  </p>
                </div>

                <div className="bg-amber-500/10 border border-amber-500/20 rounded-xl p-4 mb-6">
                  <div className="flex gap-3">
                    <AlertTriangle className="w-5 h-5 text-amber-400 shrink-0" />
                    <div>
                      <p className="text-sm font-bold text-amber-300">
                        Price verification notice
                      </p>
                      <p className="text-xs text-gray-300 mt-1">
                        Prices are collected from search results and are not independently verified.
                        Different platforms may return different products or models. Confirm the
                        product, seller, and final price on the retailer website.
                      </p>
                    </div>
                  </div>
                </div>

                {/* PLATFORM-WISE PRICE SUMMARY TABLE */}

                <div className="mb-8">
                  <div className="mb-4">
                    <h3 className="text-xl font-bold text-white">
                      Platform-wise Price Summary
                    </h3>
                    <p className="text-xs text-gray-400 mt-1">
                      Lowest numeric price found on each platform for this search keyword.
                    </p>
                  </div>

                  <div className="overflow-x-auto rounded-xl border border-white/10">
                    <table className="w-full text-sm text-left">
                      <thead className="bg-white/5 text-gray-300">
                        <tr>
                          <th className="px-4 py-3 font-semibold">Platform</th>
                          <th className="px-4 py-3 font-semibold">Products found</th>
                          <th className="px-4 py-3 font-semibold">Lowest price</th>
                          <th className="px-4 py-3 font-semibold">Comparison</th>
                        </tr>
                      </thead>
                      <tbody>
                        {comparisonPlatformSummary.map((item, index) => {
                          const isOverallLowest =
                            overallPlatformLowest &&
                            item.platform === overallPlatformLowest.platform &&
                            item.lowestPrice === overallPlatformLowest.lowestPrice;

                          return (
                            <tr key={item.platform || index}
                              className="border-t border-white/5 hover:bg-white/[0.03]">
                              <td className="px-4 py-4 font-bold text-white">
                                {item.platform}
                              </td>
                              <td className="px-4 py-4 text-gray-300">
                                {item.productCount}
                              </td>
                              <td className="px-4 py-4">
                                {item.lowestPrice != null ? (
                                  <span className={`font-extrabold ${
                                    isOverallLowest ? 'text-green-400' : 'text-accent-cyan'
                                  }`}>
                                    ₹{item.lowestPrice.toLocaleString('en-IN')}
                                  </span>
                                ) : (
                                  <span className="text-gray-500">Unavailable</span>
                                )}
                              </td>
                              <td className="px-4 py-4">
                                {isOverallLowest ? (
                                  <span className="inline-flex items-center gap-1 text-green-400 text-xs font-bold">
                                    <CheckCircle className="w-4 h-4" />
                                    Lowest found
                                  </span>
                                ) : item.lowestPrice != null ? (
                                  <span className="text-xs text-gray-400">Price found</span>
                                ) : (
                                  <span className="text-xs text-gray-500">No price</span>
                                )}
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>

                  {/* OVERALL LOWEST PRICE HIGHLIGHT */}

                  {overallPlatformLowest && (
                    <div className="mt-4 bg-green-500/10 border border-green-500/20 rounded-xl p-5">
                      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
                        <div>
                          <p className="text-xs uppercase tracking-wider text-green-300 font-bold">
                            Lowest listed price found
                          </p>
                          <h4 className="text-3xl font-black text-white mt-1">
                            ₹{overallPlatformLowest.lowestPrice.toLocaleString('en-IN')}
                          </h4>
                          <p className="text-sm text-gray-300 mt-1">
                            Platform: <strong className="text-green-300">
                              {overallPlatformLowest.platform}
                            </strong>
                          </p>
                        </div>
                        <div className="bg-green-500/10 border border-green-500/20 rounded-xl px-4 py-3">
                          <p className="text-xs text-green-300 font-semibold">
                            Lowest among returned listings
                          </p>
                        </div>
                      </div>

                      {overallPlatformLowest.lowestProduct?.url && (
                        <a href={overallPlatformLowest.lowestProduct.url}
                          target="_blank" rel="noopener noreferrer"
                          className="mt-4 inline-flex items-center gap-2 text-sm font-bold text-green-300 hover:text-white">
                          View lowest-priced listing
                          <ExternalLink className="w-4 h-4" />
                        </a>
                      )}
                    </div>
                  )}
                </div>

                {/* PLATFORM PRODUCT CARDS */}

                <div className="mb-5">
                  <h3 className="text-xl font-bold text-white">
                    Products from Each Platform
                  </h3>
                  <p className="text-xs text-gray-400 mt-1">
                    Compare the individual products and open the seller listing to confirm its price.
                  </p>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-6">
                  {comparisonResult.platforms?.map((platform, index) => {
                    const uniqueProducts = getUsableProducts(platform.products || []);

                    return (
                      <div key={platform.platform || index}
                        className="bg-dark-bg/70 border border-white/10 rounded-2xl p-5 flex flex-col hover:border-violet-500/30 transition">

                        <div className="flex justify-between items-center mb-4">
                          <h3 className="text-xl font-bold text-white">
                            {platform.platform}
                          </h3>
                          <span className={`text-[10px] px-3 py-1 rounded-full border ${
                            platform.status === 'success'
                              ? 'bg-green-500/10 text-green-300 border-green-500/20'
                              : 'bg-gray-500/10 text-gray-300 border-gray-500/20'
                          }`}>
                            {platform.status === 'success' ? 'Results retrieved' : 'No results'}
                          </span>
                        </div>

                        {uniqueProducts.length > 0 ? (
                          <div className="space-y-4 flex-1">
                            {uniqueProducts.map((product, productIndex) => (
                              <div key={product.url
                                ? getCanonicalUrl(product.url)
                                : productIndex}
                                className="bg-white/[0.03] border border-white/5 rounded-xl p-3">

                                <div className="flex gap-3">
                                  <div className="w-24 h-24 shrink-0 bg-white rounded-lg flex items-center justify-center overflow-hidden p-2">
                                    {product.image ? (
                                      <img src={product.image}
                                        alt={product.name || 'Product'}
                                        loading="lazy"
                                        className="w-full h-full object-contain"
                                        onError={(e) => {
                                          e.currentTarget.style.display = 'none';
                                        }} />
                                    ) : (
                                      <ImageIcon className="w-8 h-8 text-gray-400" />
                                    )}
                                  </div>

                                  <div className="flex-1 min-w-0">
                                    <h4 className="text-sm font-semibold text-gray-200 line-clamp-3">
                                      {String(product.name || 'Product').replace(/\s+/g, ' ').trim()}
                                    </h4>

                                    <p className="text-xl font-extrabold text-accent-cyan mt-2">
                                      {product.price != null && Number.isFinite(Number(product.price))
                                        ? `₹${Number(product.price).toLocaleString('en-IN')}`
                                        : 'Price unavailable'}
                                    </p>

                                    {product.rating != null && Number.isFinite(Number(product.rating)) && (
                                      <p className="text-xs text-yellow-300 mt-1">
                                        ★ {product.rating}
                                        {product.review_count != null
                                          ? ` · ${product.review_count} reviews`
                                          : ''}
                                      </p>
                                    )}

                                    <p className="text-[10px] text-amber-300 mt-2">
                                      {product.price_status === 'scraped_unverified'
                                        ? 'Scraped price · Unverified'
                                        : 'Price not available'}
                                    </p>
                                  </div>
                                </div>

                                {product.url && (
                                  <a href={product.url} target="_blank" rel="noopener noreferrer"
                                    className="mt-3 flex items-center justify-center gap-2 text-xs font-bold text-violet-300 hover:text-white bg-violet-600/10 hover:bg-violet-600 border border-violet-500/20 py-2.5 rounded-lg transition">
                                    View Product <ExternalLink className="w-3 h-3" />
                                  </a>
                                )}
                              </div>
                            ))}
                          </div>
                        ) : (
                          <div className="flex-1 py-6 text-center">
                            <ImageIcon className="w-8 h-8 text-gray-600 mx-auto mb-3" />
                            <p className="text-sm font-semibold text-gray-300">
                              No scraped products returned
                            </p>
                            <p className="text-xs text-gray-500 mt-2">
                              This platform did not return usable product results for this search.
                            </p>
                          </div>
                        )}

                        {platform.search_url && (
                          <a href={platform.search_url} target="_blank" rel="noopener noreferrer"
                            className="mt-5 w-full bg-violet-600/10 hover:bg-violet-600 text-violet-300 hover:text-white border border-violet-500/20 py-3 rounded-xl text-sm font-bold flex items-center justify-center gap-2 transition">
                            Search on {platform.platform}
                            <ExternalLink className="w-4 h-4" />
                          </a>
                        )}
                      </div>
                    );
                  })}
                </div>

                {/* LOWEST LISTED PRICE FROM BACKEND */}

                <div className="mt-7 bg-dark-bg border border-white/10 rounded-2xl p-6">
                  <div className="flex items-center gap-3 mb-3">
                    <div className="bg-green-500/10 p-3 rounded-xl">
                      <BarChart2 className="w-5 h-5 text-green-400" />
                    </div>
                    <div>
                      <h3 className="text-lg font-bold text-white">
                        Lowest listed price among these search results
                      </h3>
                      <p className="text-xs text-gray-500">
                        Among the products returned for this search
                      </p>
                    </div>
                  </div>

                  {comparisonResult.lowest_price != null ? (
                    <p className="text-2xl font-extrabold text-accent-cyan">
                      ₹{Number(comparisonResult.lowest_price).toLocaleString('en-IN')}
                      <span className="text-sm text-gray-400 font-medium ml-2">
                        on {comparisonResult.lowest_price_platform}
                      </span>
                    </p>
                  ) : (
                    <p className="text-sm text-gray-400">
                      No numeric prices were retrieved. Open the platform search links to check current prices.
                    </p>
                  )}

                  <p className="text-xs text-amber-300 mt-4">
                    These are search results for the same keyword, not verified listings
                    of the exact same product or model. Prices are scraped and may be
                    outdated or inaccurate. Confirm the product, seller, and final price
                    on the retailer website.
                  </p>
                </div>
              </div>
            )}
          </div>
        )}

        {/* NORMAL SEARCH RESULTS */}

        {searchResults?.length > 0 && !isLoading && (
          <div className="mb-12">
            <h2 className="text-xl font-bold mb-6 text-gray-300">
              🔍 Select a product to analyze:
            </h2>

            <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-6">
              {searchResults.map((prod, idx) => (
                <div key={prod.url || idx}
                  className="bg-dark-card/60 border border-white/5 rounded-2xl p-4 flex flex-col justify-between hover:scale-[1.02] hover:border-accent-violet/30 transition">

                  <div>
                    {prod.image && (
                      <div className="aspect-square bg-dark-bg/40 rounded-xl overflow-hidden mb-3 flex items-center justify-center p-2">
                        <img src={prod.image} alt={prod.name}
                          className="max-h-full max-w-full object-contain" />
                      </div>
                    )}

                    <h3 className="text-sm font-semibold text-gray-200 line-clamp-2 mb-1">
                      {prod.name}
                    </h3>
                    <p className="text-accent-cyan font-extrabold text-lg mb-4">
                      {prod.price}
                    </p>
                  </div>

                  <button onClick={() => triggerAnalysis(prod.url)}
                    className="w-full bg-accent-violet/10 hover:bg-accent-violet text-accent-violet hover:text-white font-bold text-xs py-2.5 rounded-xl border border-accent-violet/20 transition">
                    Analyze Insights
                    <ArrowRight className="w-3 h-3 inline ml-1" />
                  </button>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* MAIN AI ANALYSIS DASHBOARD */}

        {analysisResult && !isLoading && (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 animate-fade-in">

            <div className="lg:col-span-12 flex justify-end">
              <button onClick={handleSaveAnalysis} disabled={savingAnalysis}
                className="bg-violet-600 hover:bg-violet-700 disabled:opacity-50 text-white px-5 py-3 rounded-xl font-semibold">
                <Heart className="w-4 h-4 inline mr-2" />
                {savingAnalysis ? 'Saving...' : 'Save Analysis'}
              </button>
            </div>

            {/* LEFT COLUMN */}

            <div className="lg:col-span-5 flex flex-col gap-8">

              {/* PRODUCT DETAILS */}

              <div className="bg-dark-card/50 border border-white/5 rounded-2xl p-6 shadow-xl">
                <span className="text-xs font-bold text-accent-pink uppercase tracking-widest bg-accent-pink/10 px-2.5 py-1 rounded-full mb-3 inline-block">
                  Product Scraped
                </span>

                <h2 className="text-xl font-bold mb-2 text-gray-100">
                  {analysisResult?.product_details?.name}
                </h2>

                <h3 className="text-2xl font-black text-accent-cyan mb-4">
                  {analysisResult?.product_details?.price}
                </h3>

                {analysisResult?.product_details?.image && (
                  <div className="bg-dark-bg/30 border border-white/5 rounded-xl p-4 flex items-center justify-center mb-4">
                    <img src={analysisResult.product_details.image} alt="Product"
                      className="max-h-64 object-contain" />
                  </div>
                )}

                {analysisResult?.description &&
                  analysisResult.description !== 'N/A' && (
                    <div className="bg-[#121421] rounded-xl p-3 border border-white/5 text-xs text-gray-400">
                      <span className="font-bold text-gray-300 block mb-1">
                        📝 Specs Highlights:
                      </span>
                      "{analysisResult.description}"
                    </div>
                  )}
              </div>

              {/* COMPUTER VISION */}

              {analysisResult?.cv_analysis &&
                !analysisResult.cv_analysis.error && (
                  <div className="bg-dark-card/50 border border-white/5 rounded-2xl p-6 shadow-xl">
                    <h3 className="text-lg font-bold mb-4 flex items-center gap-2">
                      <Sparkles className="w-5 h-5 text-accent-violet" />
                      Computer Vision Integrity Check
                    </h3>

                    <div className={`p-4 rounded-xl mb-4 border ${
                      analysisResult.cv_analysis.consistency_status === 'Matched'
                        ? 'bg-green-500/10 border-green-500/20 text-green-400'
                        : 'bg-red-500/10 border-red-500/20 text-red-400'
                    }`}>
                      <div className="flex items-center gap-2 font-bold mb-1">
                        {analysisResult.cv_analysis.consistency_status === 'Matched'
                          ? <CheckCircle className="w-5 h-5" />
                          : <AlertTriangle className="w-5 h-5" />}
                        Listing Status: {analysisResult.cv_analysis.consistency_status}
                      </div>

                      <p className="text-xs text-gray-400 leading-relaxed">
                        {analysisResult.cv_analysis.consistency_status === 'Matched'
                          ? `AI image and description consistency score: ${analysisResult.cv_analysis.consistency_score}%.`
                          : `Potential description mismatch. Image consistency score: ${analysisResult.cv_analysis.consistency_score}%.`}
                      </p>
                    </div>

                    <div className="flex justify-between text-xs font-semibold text-gray-400 mb-1">
                      <span>Aesthetic Score (CLIP)</span>
                      <span>{analysisResult.cv_analysis.clip_aesthetic_score}/100</span>
                    </div>

                    <div className="w-full bg-dark-bg/80 h-2 rounded-full overflow-hidden mb-4">
                      <div className="bg-accent-violet h-full"
                        style={{
                          width: `${Math.max(0, Math.min(100, Number(analysisResult.cv_analysis.clip_aesthetic_score) || 0))}%`
                        }} />
                    </div>

                    <p className="text-xs text-gray-500">
                      Resolution: {analysisResult.cv_analysis.width}x{analysisResult.cv_analysis.height}
                      {' | '}Sharpness Metric: {analysisResult.cv_analysis.blur_metric}
                    </p>
                  </div>
                )}

              {/* PRICE FORECAST */}

              {analysisResult?.timeseries_analysis && (
                <div className="bg-dark-card/50 border border-white/5 rounded-2xl p-6 shadow-xl">
                  <h3 className="text-lg font-bold mb-4 flex items-center gap-2">
                    <BarChart2 className="w-5 h-5 text-accent-pink" />
                    14-Day Price Forecast (Prophet)
                  </h3>

                  <div className="bg-accent-violet/10 border border-accent-violet/20 rounded-xl p-3 text-sm text-gray-300 font-semibold mb-4 text-center">
                    Signal: {analysisResult.timeseries_analysis.indicators?.signal ?? 'N/A'}
                  </div>

                  <div className="grid grid-cols-2 gap-4 mb-4">
                    <div className="bg-dark-bg/40 border border-white/5 p-3 rounded-xl text-center">
                      <span className="text-xs text-gray-500 block mb-1">Support Level</span>
                      <span className="font-bold text-gray-200">
                        {Number.isFinite(Number(analysisResult.timeseries_analysis.indicators?.support))
                          ? `₹${Math.round(Number(analysisResult.timeseries_analysis.indicators.support))}`
                          : 'N/A'}
                      </span>
                    </div>

                    <div className="bg-dark-bg/40 border border-white/5 p-3 rounded-xl text-center">
                      <span className="text-xs text-gray-500 block mb-1">Resistance Level</span>
                      <span className="font-bold text-gray-200">
                        {Number.isFinite(Number(analysisResult.timeseries_analysis.indicators?.resistance))
                          ? `₹${Math.round(Number(analysisResult.timeseries_analysis.indicators.resistance))}`
                          : 'N/A'}
                      </span>
                    </div>
                  </div>

                  {renderSVGChart(
                    analysisResult.timeseries_analysis.history,
                    analysisResult.timeseries_analysis.forecast
                  )}

                  <span className="text-[10px] text-gray-500 text-center block mt-2">
                    Solid line: historical prices | Dashed line: Prophet predictions.
                  </span>
                </div>
              )}
            </div>

            {/* RIGHT COLUMN */}

            <div className="lg:col-span-7 flex flex-col gap-8">

              {/* SENTIMENT ANALYSIS */}

              <div className="bg-dark-card/50 border border-white/5 rounded-2xl p-6 shadow-xl">
                <h3 className="text-lg font-bold mb-6 flex items-center gap-2">
                  <BarChart2 className="w-5 h-5 text-accent-violet" />
                  Sentiment Analysis (RoBERTa)
                </h3>

                <div className="grid grid-cols-3 gap-4 mb-6">
                  {[
                    {
                      label: 'Positive 😊',
                      value: analysisResult.nlp_analysis?.overall_sentiment?.positive,
                      color: 'text-green-400',
                      bg: 'bg-green-500/5 border-green-500/10'
                    },
                    {
                      label: 'Negative 😡',
                      value: analysisResult.nlp_analysis?.overall_sentiment?.negative,
                      color: 'text-red-400',
                      bg: 'bg-red-500/5 border-red-500/10'
                    },
                    {
                      label: 'Neutral 😐',
                      value: analysisResult.nlp_analysis?.overall_sentiment?.neutral,
                      color: 'text-yellow-400',
                      bg: 'bg-yellow-500/5 border-yellow-500/10'
                    }
                  ].map((item) => (
                    <div key={item.label}
                      className={`text-center p-3 border rounded-xl ${item.bg}`}>
                      <span className="text-xs text-gray-500 block mb-1">
                        {item.label}
                      </span>
                      <span className={`text-2xl font-black ${item.color}`}>
                        {item.value ?? 'N/A'}{item.value != null ? '%' : ''}
                      </span>
                    </div>
                  ))}
                </div>

                {analysisResult.nlp_analysis?.absa_scorecard &&
                  Object.keys(analysisResult.nlp_analysis.absa_scorecard).length > 0 && (
                    <div>
                      <h4 className="text-sm font-bold text-gray-300 mb-3">
                        Aspect-Based Satisfaction Ratings:
                      </h4>

                      <div className="space-y-4">
                        {Object.entries(analysisResult.nlp_analysis.absa_scorecard).map(
                          ([aspect, data]) => (
                            <div key={aspect}>
                              <div className="flex justify-between text-xs font-semibold text-gray-400 mb-1">
                                <span>{aspect} (Mentions: {data.count})</span>
                                <span className="text-gray-200">{data.rating}/100</span>
                              </div>
                              <div className="w-full bg-dark-bg/80 h-1.5 rounded-full overflow-hidden">
                                <div className="bg-accent-pink h-full"
                                  style={{
                                    width: `${Math.max(0, Math.min(100, Number(data.rating) || 0))}%`
                                  }} />
                              </div>
                            </div>
                          )
                        )}
                      </div>
                    </div>
                  )}
              </div>

              {/* FAKE REVIEW DETECTION */}

              {analysisResult.nlp_analysis?.fake_analysis && (
                <div className="bg-dark-card/50 border border-white/5 rounded-2xl p-6 shadow-xl">
                  <h3 className="text-lg font-bold mb-4 flex items-center gap-2">
                    <ShieldCheck className="w-5 h-5 text-accent-cyan" />
                    Syntactic Spam & Fraud Detection
                  </h3>

                  <div className="grid grid-cols-2 gap-4 mb-4">
                    <div className="bg-green-500/5 border border-green-500/10 p-3 rounded-xl text-center">
                      <span className="text-xs text-gray-500 block">Genuine Reviews</span>
                      <span className="text-xl font-bold text-green-400">
                        {analysisResult.nlp_analysis.fake_analysis.real_percent ?? 'N/A'}%
                      </span>
                    </div>

                    <div className="bg-red-500/5 border border-red-500/10 p-3 rounded-xl text-center">
                      <span className="text-xs text-gray-500 block">Flagged Suspicious</span>
                      <span className="text-xl font-bold text-red-400">
                        {analysisResult.nlp_analysis.fake_analysis.fake_percent ?? 'N/A'}%
                      </span>
                    </div>
                  </div>

                  {analysisResult.nlp_analysis.fake_analysis.flagged_reviews?.length > 0 ? (
                    <div className="space-y-3">
                      <span className="text-xs font-bold text-gray-400">
                        Flagged Reviews Details:
                      </span>

                      {analysisResult.nlp_analysis.fake_analysis.flagged_reviews.map(
                        (review, idx) => (
                          <div key={idx}
                            className="bg-red-500/5 border border-red-500/10 rounded-xl p-3 text-xs leading-relaxed text-gray-300">
                            <p className="italic mb-2">"{review.review}"</p>
                            <span className="text-red-400 font-bold block">
                              Reason: {Array.isArray(review.reasons)
                                ? review.reasons.join(', ')
                                : review.reasons}
                            </span>
                          </div>
                        )
                      )}
                    </div>
                  ) : (
                    <div className="text-sm text-green-400 bg-green-500/5 border border-green-500/10 p-3 rounded-xl text-center font-semibold">
                      No suspicious reviews were detected in the analyzed batch.
                    </div>
                  )}
                </div>
              )}

              {/* AI REVIEW SUMMARY */}

              <div className="bg-dark-card/50 border border-white/5 rounded-2xl p-6 shadow-xl">
                <h3 className="text-lg font-bold mb-4 flex items-center gap-2">
                  <Sparkles className="w-5 h-5 text-accent-violet" />
                  AI Reviews Summary (Llama 3.1)
                </h3>

                <div className="bg-dark-bg/30 border border-white/5 rounded-xl p-4 text-sm leading-relaxed text-gray-300">
                  {analysisResult.nlp_analysis?.ai_summary || 'No review summary available.'}
                </div>

                {analysisResult.nlp_analysis?.top_themes?.length > 0 && (
                  <div className="mt-4">
                    <span className="text-xs font-bold text-gray-500 block mb-2">
                      DYNAMIC EXTRACTED KEYWORDS:
                    </span>
                    <div className="flex flex-wrap gap-2">
                      {analysisResult.nlp_analysis.top_themes.map((theme, idx) => (
                        <span key={idx}
                          className="bg-dark-bg/80 border border-white/5 text-gray-300 text-xs px-2.5 py-1 rounded-lg">
                          {Array.isArray(theme)
                            ? `${theme[0]} (${theme[1]}x)`
                            : String(theme)}
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </div>

              {/* RAW REVIEWS */}

              {analysisResult.raw_reviews?.length > 0 && (
                <div className="bg-dark-card/50 border border-white/5 rounded-2xl p-6 shadow-xl">
                  <h3 className="text-lg font-bold mb-4">
                    Raw Reviews Feed ({analysisResult.raw_reviews_count ?? analysisResult.raw_reviews.length})
                  </h3>

                  <div className="max-h-60 overflow-y-auto space-y-3 pr-2">
                    {analysisResult.raw_reviews.map((review, idx) => (
                      <div key={idx}
                        className="bg-dark-bg/20 border border-white/5 rounded-xl p-3 text-xs text-gray-300 leading-relaxed">
                        <strong>{idx + 1}.</strong> {review}
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>

            {/* AI RECOMMENDATIONS */}

            {analysisResult.recommendations?.length > 0 && (
              <div className="lg:col-span-12 mt-8">
                <h2 className="text-2xl font-bold mb-6 text-gray-300 flex items-center gap-2">
                  <Heart className="w-6 h-6 text-accent-pink fill-accent-pink/10" />
                  AI Suggested Alternatives
                </h2>

                <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-6">
                  {analysisResult.recommendations.map((item, idx) => (
                    <div key={idx}
                      className="bg-dark-card/50 border border-white/5 rounded-2xl p-4 flex flex-col justify-between hover:border-accent-pink/30 transition">

                      <div>
                        {item.image && (
                          <div className="aspect-[4/3] bg-dark-bg/30 rounded-xl overflow-hidden mb-3 flex items-center justify-center p-2">
                            <img src={item.image} alt={item.name}
                              className="max-h-full max-w-full object-contain" />
                          </div>
                        )}

                        <h3 className="text-sm font-semibold text-gray-200 line-clamp-2 mb-1">
                          {item.name}
                        </h3>

                        <p className="text-accent-cyan font-extrabold text-lg mb-2">
                          {item.price}
                        </p>

                        {item.price_diff_pct > 0 ? (
                          <span className="text-[10px] font-bold text-green-400 bg-green-500/10 px-2 py-0.5 rounded-full inline-block">
                            💰 Save {item.price_diff_pct}% compared to current!
                          </span>
                        ) : item.price_diff_pct < 0 ? (
                          <span className="text-[10px] font-bold text-amber-400 bg-amber-500/10 px-2 py-0.5 rounded-full inline-block">
                            📈 Costs {-item.price_diff_pct}% more
                          </span>
                        ) : (
                          <span className="text-[10px] font-bold text-gray-400 bg-gray-500/10 px-2 py-0.5 rounded-full inline-block">
                            Same Price
                          </span>
                        )}
                      </div>

                      <button onClick={() => triggerAnalysis(item.url)}
                        className="w-full bg-accent-pink/10 hover:bg-accent-pink text-accent-pink hover:text-white font-bold text-xs py-2 rounded-xl border border-accent-pink/20 transition mt-4">
                        Scan This Instead 🔍
                      </button>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </main>
    </div>
  );
}