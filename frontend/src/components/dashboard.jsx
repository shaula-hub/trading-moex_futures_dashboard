import React, { useState, useEffect } from "react";
import { Search, RefreshCw, TrendingUp, TrendingDown, Filter, ChevronLeft, ChevronRight, Activity, BarChart3, Clock, AlertCircle } from "lucide-react";

// API Service
const API_BASE_URL = import.meta.env.VITE_API_URL || "http://localhost:8000";

const apiService = {
  async getDerivatives(filters = {}) {
    const params = new URLSearchParams();
    if (filters.page) params.append("page", filters.page);
    if (filters.page_size) params.append("page_size", filters.page_size);
    if (filters.active_only !== undefined)
      params.append("active_only", filters.active_only);

    const response = await fetch(`${API_BASE_URL}/derivatives?${params}`);
    if (!response.ok) throw new Error("Failed to fetch derivatives");
    return response.json();
  },

  async getAssets() {
    const response = await fetch(`${API_BASE_URL}/assets`);
    if (!response.ok) throw new Error("Failed to fetch assets");
    return response.json();
  },
};

// Modern Dashboard Component
const DerivativesDashboard = () => {

  console.log("Dashboard component is rendering!");

  // State management
  const [derivatives, setDerivatives] = useState([]);
  const [allDerivatives, setAllDerivatives] = useState([]);
  const [assets, setAssets] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);
  const [lastUpdated, setLastUpdated] = useState("");
  const [marketStatus, setMarketStatus] = useState("");
  const [liveDataCount, setLiveDataCount] = useState(0);

  // Pagination state
  const [currentPage, setCurrentPage] = useState(1);
  const [pageSize, setPageSize] = useState(10);
  const [totalCount, setTotalCount] = useState(0);
  const [totalPages, setTotalPages] = useState(1);

  // Filter state
  const [selectedAsset, setSelectedAsset] = useState("");
  const [minVolume, setMinVolume] = useState("");
  const [activeOnly, setActiveOnly] = useState(true);
  const [globalSearchTerm, setGlobalSearchTerm] = useState("");

  // Sorting state
  const [sortBy, setSortBy] = useState("secid");
  const [sortOrder, setSortOrder] = useState("asc");

  // Loading states
  const [isRefreshing, setIsRefreshing] = useState(false);

  // Load data
  const loadData = async () => {
    try {
      setLoading(true);
      setIsRefreshing(true);
      let allInstruments = [];
      let page = 1;
      let firstResponse = null;

      while (true) {
        const data = await apiService.getDerivatives({
          page: page,
          page_size: 100,
          active_only: activeOnly,
        });

        if (page === 1) firstResponse = data;
        allInstruments = [...allInstruments, ...data.instruments];

        if (!data.has_next) break;
        page++;
      }

      setAllDerivatives(allInstruments);
      setDerivatives(allInstruments);
      setLastUpdated(firstResponse.last_updated);
      setMarketStatus(firstResponse.market_status);
      setLiveDataCount(firstResponse.live_data_count);
      setTotalCount(allInstruments.length);
    } catch (err) {
      setError(`Backend connection failed: ${err.message}`);
    } finally {
      setLoading(false);
      setIsRefreshing(false);
    }
  };

  const isWeekend = () => {
    const day = new Date().getDay();
    return day === 0 || day === 6; // 0 = Sunday, 6 = Saturday
  };

  // Sort handler
  const handleSort = (field) => {
    let newOrder = "asc";
    if (sortBy === field && sortOrder === "asc") {
      newOrder = "desc";
    }

    const sorted = [...derivatives].sort((a, b) => {
      let aVal = a[field];
      let bVal = b[field];

      if (!aVal && !bVal) return 0;
      if (!aVal) return 1;
      if (!bVal) return -1;

      if (typeof aVal === "string") {
        aVal = aVal.toLowerCase();
        bVal = bVal.toLowerCase();
      }

      return newOrder === "asc" ? (aVal > bVal ? 1 : -1) : aVal < bVal ? 1 : -1;
    });

    setDerivatives(sorted);
    setSortBy(field);
    setSortOrder(newOrder);
  };

  // Load assets
  const loadAssets = async () => {
    try {
      const data = await apiService.getAssets();
      setAssets(data.assets);
    } catch (err) {
      console.error("Error loading assets:", err);
    }
  };

  // Initial load
  useEffect(() => {
    loadAssets();
    loadData();
  }, []);

  // Filter effect
  useEffect(() => {
    let filtered = allDerivatives;

    if (selectedAsset) {
      filtered = filtered.filter((i) => i.asset_code === selectedAsset);
    }
    if (minVolume) {
      filtered = filtered.filter((i) => i.volume >= parseInt(minVolume));
    }
    if (globalSearchTerm) {
      const term = globalSearchTerm.toLowerCase();
      filtered = filtered.filter(
        (i) =>
          i.secid.toLowerCase().includes(term) ||
          i.shortname.toLowerCase().includes(term)
      );
    }

    setDerivatives(filtered);
    setTotalCount(filtered.length);
    setCurrentPage(1);
  }, [allDerivatives, selectedAsset, minVolume, globalSearchTerm]);

  // Pagination effect
  useEffect(() => {
    setTotalPages(Math.ceil(derivatives.length / pageSize));
  }, [derivatives, pageSize]);

  // Display data
  const displayedDerivatives = derivatives.slice(
    (currentPage - 1) * pageSize,
    currentPage * pageSize
  );

  // Format helpers
  const formatPrice = (price) => price ? price.toFixed(2) : "-";
  const formatVolume = (volume) => volume ? volume.toLocaleString() : "-";
  const formatChange = (change, changePercent) => {
    if (!change) return "-";
    const sign = change > 0 ? "+" : "";
    return `${sign}${change.toFixed(2)} (${sign}${changePercent?.toFixed(2) || 0}%)`;
  };

  // Market status styling
  const getMarketStatusStyle = () => {
    if (isWeekend()) return "bg-gray-500 text-white";
    
    switch (marketStatus) {
      case "main_session":
        return "bg-green-500 text-white animate-pulse";
      case "evening_session":
        return "bg-amber-500 text-white";
      case "closed":
        return "bg-red-500 text-white";
      default:
        return "bg-gray-500 text-white";
    }
  };

  // getMarketStatusText
  const getMarketStatusText = () => {
    if (isWeekend()) return "ВЫХОДНОЙ ДЕНЬ";
    
    switch (marketStatus) {
      case "main_session":
        return "ТОРГИ ОТКРЫТЫ";
      case "evening_session":
        return "ВЕЧЕРНЯЯ СЕССИЯ";
      case "closed":
        return "ТОРГИ ЗАКРЫТЫ";
      default:
        return "СТАТУС НЕИЗВЕСТЕН";
    }
  };
  
  return (
    <div className="min-h-screen bg-gradient-to-br from-gray-900 via-gray-800 to-gray-900 text-white">
      {/* Header */}
      <div className="border-b border-gray-700 bg-black/30 backdrop-blur-md sticky top-0 z-10">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-4">
          <div className="flex justify-between items-center">
            <div className="flex items-center gap-3">
              <BarChart3 className="w-8 h-8 text-blue-400" />
              <div>
                <h1 className="text-2xl font-bold bg-gradient-to-r from-blue-400 to-purple-400 bg-clip-text text-transparent">
                  MOEX Futures Dashboard
                </h1>
                <p className="text-xs text-gray-400 mt-1">
                  Фьючерсы Московской биржи
                </p>
              </div>
            </div>
            <div className="flex items-center gap-4">
              <div className={`px-3 py-1.5 rounded-full text-xs font-bold ${getMarketStatusStyle()}`}>
                {getMarketStatusText()}
              </div>
              <div className="text-right">
                <div className="text-xs text-gray-400 flex items-center gap-1">
                  <Clock className="w-3 h-3" />
                  Обновлено: {new Date(lastUpdated).toLocaleTimeString()}
                </div>
                <div className="text-xs text-blue-400 font-semibold">
                  {totalCount} контрактов • {liveDataCount} активных
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Stats Cards */}
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-4 mb-6">
          <div className="bg-gradient-to-br from-blue-600/20 to-blue-800/20 backdrop-blur-md rounded-xl p-4 border border-blue-500/30">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-blue-300 text-xs font-medium">Найдено контрактов</p>
                <p className="text-2xl font-bold text-white mt-1">{allDerivatives.length}</p>
                </div>
              <Activity className="w-8 h-8 text-blue-400" />
            </div>
          </div>
          <div className="bg-gradient-to-br from-green-600/20 to-green-800/20 backdrop-blur-md rounded-xl p-4 border border-green-500/30">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-green-300 text-xs font-medium">Всего контрактов с данными</p>
                <p className="text-2xl font-bold text-white mt-1">{liveDataCount}</p>
              </div>
              <TrendingUp className="w-8 h-8 text-green-400" />
            </div>
          </div>
          <div className="bg-gradient-to-br from-purple-600/20 to-purple-800/20 backdrop-blur-md rounded-xl p-4 border border-purple-500/30">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-purple-300 text-xs font-medium">Страница</p>
                <p className="text-2xl font-bold text-white mt-1">{currentPage}/{totalPages}</p>
              </div>
              <Filter className="w-8 h-8 text-purple-400" />
            </div>
          </div>
          <div className="bg-gradient-to-br from-amber-600/20 to-amber-800/20 backdrop-blur-md rounded-xl p-4 border border-amber-500/30">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-amber-300 text-xs font-medium">На странице</p>
                <p className="text-2xl font-bold text-white mt-1">{displayedDerivatives.length}</p>
              </div>
              <BarChart3 className="w-8 h-8 text-amber-400" />
            </div>
          </div>
        </div>

        {/* Filters */}
        <div className="bg-gray-800/50 backdrop-blur-md rounded-xl p-4 border border-gray-700 mb-6">
          <div className="grid grid-cols-1 md:grid-cols-5 gap-4">
            <div className="relative">
              <Search className="absolute left-3 top-1/2 transform -translate-y-1/2 text-gray-400 w-4 h-4" />
              <input
                type="text"
                value={globalSearchTerm}
                onChange={(e) => setGlobalSearchTerm(e.target.value)}
                placeholder="Поиск контракта..."
                className="w-full bg-gray-900/50 border border-gray-600 rounded-lg pl-10 pr-3 py-2 text-sm text-white placeholder-gray-400 focus:outline-none focus:border-blue-500 focus:ring-1 focus:ring-blue-500 transition-all"
              />
            </div>
            
            <select
              value={selectedAsset}
              onChange={(e) => setSelectedAsset(e.target.value)}
              className="bg-gray-900/50 border border-gray-600 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-blue-500 focus:ring-1 focus:ring-blue-500 transition-all"
            >
              <option value="">Все активы</option>
              {assets.map((asset) => (
                <option key={asset} value={asset}>{asset}</option>
              ))}
            </select>

            <input
              type="number"
              value={minVolume}
              onChange={(e) => setMinVolume(e.target.value)}
              placeholder="Мин. объём"
              className="bg-gray-900/50 border border-gray-600 rounded-lg px-3 py-2 text-sm text-white placeholder-gray-400 focus:outline-none focus:border-blue-500 focus:ring-1 focus:ring-blue-500 transition-all"
            />

            <select
              value={pageSize}
              onChange={(e) => {
                setPageSize(parseInt(e.target.value));
                setCurrentPage(1);
              }}
              className="bg-gray-900/50 border border-gray-600 rounded-lg px-3 py-2 text-sm text-white focus:outline-none focus:border-blue-500 focus:ring-1 focus:ring-blue-500 transition-all"
            >
              <option value="10">10 на странице</option>
              <option value="25">25 на странице</option>
              <option value="50">50 на странице</option>
              <option value="100">100 на странице</option>
            </select>

            <div className="flex gap-2">
              {/* <label className="flex items-center gap-2 text-sm">
                <input
                  type="checkbox"
                  checked={activeOnly}
                  onChange={(e) => setActiveOnly(e.target.checked)}
                  className="rounded border-gray-600 bg-gray-900/50 text-blue-500 focus:ring-blue-500"
                />
                <span className="text-gray-300">Только активные</span>
              </label> */}
              
              <button
                onClick={loadData}
                disabled={isRefreshing}
                className="flex items-center gap-2 bg-blue-600 hover:bg-blue-700 disabled:bg-gray-600 px-4 py-2 rounded-lg text-sm font-medium transition-all disabled:cursor-not-allowed"
              >
                <RefreshCw className={`w-4 h-4 ${isRefreshing ? 'animate-spin' : ''}`} />
                Обновить
              </button>
            </div>
          </div>
        </div>

        {/* Loading State */}
        {loading && (
          <div className="flex flex-col items-center justify-center py-20">
            <div className="animate-spin rounded-full h-16 w-16 border-t-2 border-b-2 border-blue-500 mb-4"></div>
            <p className="text-gray-400">Загрузка данных...</p>
          </div>
        )}

        {/* Error State */}
        {error && (
          <div className="bg-red-500/10 border border-red-500/50 rounded-xl p-4 mb-6">
            <div className="flex items-center gap-2">
              <AlertCircle className="w-5 h-5 text-red-400" />
              <p className="text-red-400">{error}</p>
            </div>
            <p className="text-xs text-gray-400 mt-2">
              Убедитесь что Python backend запущен: <code className="bg-gray-800 px-2 py-1 rounded">python futures_main_comprehensive.py</code>
            </p>
          </div>
        )}

        {/* Data Table */}
        {!loading && !error && (
          <>
            <div className="bg-gray-800/30 backdrop-blur-md rounded-xl border border-gray-700 overflow-hidden">
              <div className="overflow-x-auto">
                <table className="w-full">
                  <thead>
                    <tr className="bg-gray-900/50 border-b border-gray-700">
                      <th 
                        onClick={() => handleSort("secid")}
                        className="px-4 py-3 text-left text-xs font-bold text-gray-300 uppercase tracking-wider cursor-pointer hover:bg-gray-800/50 transition-all"
                      >
                        <div className="flex items-center gap-1">
                          Контракт
                          {sortBy === "secid" && (
                            <span className={sortBy === "secid" ? "text-green-400" : "text-blue-400/40"}>
                              {sortBy === "secid" ? (sortOrder === "asc" ? "↑" : "↓") : "↕"}
                            </span>
                          )}
                        </div>
                      </th>
                      <th 
                        onClick={() => handleSort("shortname")}
                        className="px-4 py-3 text-left text-xs font-bold text-gray-300 uppercase tracking-wider cursor-pointer hover:bg-gray-800/50 transition-all"
                      >
                        <div className="flex items-center gap-1">
                          Название контракта / Эмитент
                          {sortBy === "shortname" && (
                            <span className={sortBy === "secid" ? "text-green-400" : "text-blue-400/40"}>
                              {sortBy === "secid" ? (sortOrder === "asc" ? "↑" : "↓") : "↕"}
                            </span>
                          )}
                        </div>
                      </th>
                      <th 
                        onClick={() => handleSort("last_price")}
                        className="px-4 py-3 text-left text-xs font-bold text-gray-300 uppercase tracking-wider cursor-pointer hover:bg-gray-800/50 transition-all"
                      >
                        <div className="flex items-center gap-1">
                          Последняя цена
                          {sortBy === "last_price" && (
                            <span className={sortBy === "secid" ? "text-green-400" : "text-blue-400/40"}>
                              {sortBy === "secid" ? (sortOrder === "asc" ? "↑" : "↓") : "↕"}
                            </span>
                          )}
                        </div>
                      </th>
                      <th 
                        onClick={() => handleSort("change")}
                        className="px-4 py-3 text-left text-xs font-bold text-gray-300 uppercase tracking-wider cursor-pointer hover:bg-gray-800/50 transition-all"
                      >
                        <div className="flex items-center gap-1">
                          Изменение
                          {sortBy === "change" && (
                            <span className={sortBy === "secid" ? "text-green-400" : "text-blue-400/40"}>
                              {sortBy === "secid" ? (sortOrder === "asc" ? "↑" : "↓") : "↕"}
                            </span>
                          )}
                        </div>
                      </th>
                      <th 
                        onClick={() => handleSort("spread")}
                        className="px-4 py-3 text-left text-xs font-bold text-gray-300 uppercase tracking-wider cursor-pointer hover:bg-gray-800/50 transition-all"
                      >
                        <div className="flex items-center gap-1">
                          Spread
                          {sortBy === "spread" && (
                            <span className={sortBy === "secid" ? "text-green-400" : "text-blue-400/40"}>
                              {sortBy === "secid" ? (sortOrder === "asc" ? "↑" : "↓") : "↕"}
                            </span>
                          )}
                        </div>
                      </th>
                      <th 
                        onClick={() => handleSort("volume")}
                        className="px-4 py-3 text-left text-xs font-bold text-gray-300 uppercase tracking-wider cursor-pointer hover:bg-gray-800/50 transition-all"
                      >
                        <div className="flex items-center gap-1">
                          Объём
                          {sortBy === "volume" && (
                            <span className={sortBy === "secid" ? "text-green-400" : "text-blue-400/40"}>
                              {sortBy === "secid" ? (sortOrder === "asc" ? "↑" : "↓") : "↕"}
                            </span>                          )}
                        </div>
                      </th>
                      <th 
                        onClick={() => handleSort("open_interest")}
                        className="px-4 py-3 text-left text-xs font-bold text-gray-300 uppercase tracking-wider cursor-pointer hover:bg-gray-800/50 transition-all"
                      >
                        <div className="flex items-center gap-1">
                          Открытый интерес
                          {sortBy === "open_interest" && (
                            <span className={sortBy === "secid" ? "text-green-400" : "text-blue-400/40"}>
                              {sortBy === "secid" ? (sortOrder === "asc" ? "↑" : "↓") : "↕"}
                            </span>                          )}
                        </div>
                      </th>
                      <th 
                        onClick={() => handleSort("initial_margin")}
                        className="px-4 py-3 text-left text-xs font-bold text-gray-300 uppercase tracking-wider cursor-pointer hover:bg-gray-800/50 transition-all"
                      >
                        <div className="flex items-center gap-1">
                          ГО
                          {sortBy === "initial_margin" && (
                            <span className={sortBy === "secid" ? "text-green-400" : "text-blue-400/40"}>
                              {sortBy === "secid" ? (sortOrder === "asc" ? "↑" : "↓") : "↕"}
                            </span>
                          )}
                        </div>
                      </th>
                      <th 
                        onClick={() => handleSort("expiry_date")}
                        className="px-4 py-3 text-left text-xs font-bold text-gray-300 uppercase tracking-wider cursor-pointer hover:bg-gray-800/50 transition-all"
                      >
                        <div className="flex items-center gap-1">
                          Дата экспирации
                          {sortBy === "expiry_date" && (
                            <span className={sortBy === "secid" ? "text-green-400" : "text-blue-400/40"}>
                              {sortBy === "secid" ? (sortOrder === "asc" ? "↑" : "↓") : "↕"}
                            </span>                          )}
                        </div>
                      </th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-gray-700">
                    {displayedDerivatives.length === 0 ? (
                      <tr>
                        <td colSpan="9" className="px-4 py-8 text-center text-gray-400">
                          <div className="flex flex-col items-center">
                            <Search className="w-12 h-12 mb-2 text-gray-600" />
                            <p className="text-lg font-medium">Контракты не найдены</p>
                            <p className="text-sm mt-1">Попробуйте изменить параметры поиска</p>
                          </div>
                        </td>
                      </tr>
                    ) : (
                      displayedDerivatives.map((item, index) => (
                        <tr 
                          key={item.secid}
                          className="hover:bg-gray-800/30 transition-all duration-150"
                        >
                          <td className="px-4 py-3">
                            <div className="font-bold text-white">{item.secid}</div>
                            <div className="text-xs text-gray-400">{item.shortname}</div>
                          </td>
                          <td className="px-4 py-3 text-sm text-gray-300">
                            {item.underlying_asset_description || item.fullname}
                          </td>
                          <td className="px-4 py-3">
                            <span className={`font-bold ${item.volume > 0 ? 'text-green-400' : 'text-gray-400'}`}>
                              {formatPrice(item.last_price)}
                            </span>
                          </td>
                          <td className="px-4 py-3">
                            <div className={`flex items-center gap-1 font-semibold ${
                              item.change > 0 ? 'text-green-400' : 
                              item.change < 0 ? 'text-red-400' : 'text-gray-400'
                            }`}>
                              {item.change > 0 && <TrendingUp className="w-4 h-4" />}
                              {item.change < 0 && <TrendingDown className="w-4 h-4" />}
                              {formatChange(item.change, item.change_percent)}
                            </div>
                          </td>
                          <td className="px-4 py-3 text-sm font-semibold text-purple-400">
                            {item.spread?.toFixed(2) || "-"}
                          </td>
                          <td className="px-4 py-3">
                            <span className={`font-semibold ${item.volume > 0 ? 'text-blue-400' : 'text-gray-500'}`}>
                              {formatVolume(item.volume)}
                            </span>
                          </td>
                          <td className="px-4 py-3 text-sm text-gray-300">
                            {item.open_interest?.toLocaleString() || "-"}
                          </td>
                          <td className="px-4 py-3 text-sm font-semibold text-amber-400">
                            {item.initial_margin?.toLocaleString() || "-"}
                          </td>
                          <td className="px-4 py-3 text-sm text-gray-300">
                            {item.expiry_date || "-"}
                          </td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            </div>

            {/* Pagination */}
            <div className="flex justify-between items-center mt-6">
              <div className="text-sm text-gray-400">
                Показано {((currentPage - 1) * pageSize) + 1}-{Math.min(currentPage * pageSize, totalCount)} из {totalCount}
              </div>
              
              <div className="flex items-center gap-2">
                <button
                  onClick={() => setCurrentPage(1)}
                  disabled={currentPage === 1}
                  className="p-2 rounded-lg bg-gray-800/50 border border-gray-700 text-gray-300 hover:bg-gray-700 disabled:opacity-50 disabled:cursor-not-allowed transition-all"
                >
                  <ChevronLeft className="w-4 h-4" />
                </button>
                
                {[...Array(Math.min(5, totalPages))].map((_, i) => {
                  const pageNum = Math.max(1, Math.min(currentPage - 2, totalPages - 4)) + i;
                  if (pageNum > totalPages) return null;
                  return (
                    <button
                      key={pageNum}
                      onClick={() => setCurrentPage(pageNum)}
                      className={`px-3 py-1 rounded-lg transition-all ${
                        pageNum === currentPage
                          ? 'bg-blue-600 text-white'
                          : 'bg-gray-800/50 border border-gray-700 text-gray-300 hover:bg-gray-700'
                      }`}
                    >
                      {pageNum}
                    </button>
                  );
                })}
                
                <button
                  onClick={() => setCurrentPage(Math.min(totalPages, currentPage + 1))}
                  disabled={currentPage === totalPages}
                  className="p-2 rounded-lg bg-gray-800/50 border border-gray-700 text-gray-300 hover:bg-gray-700 disabled:opacity-50 disabled:cursor-not-allowed transition-all"
                >
                  <ChevronRight className="w-4 h-4" />
                </button>
              </div>
            </div>
          </>
        )}
      </div>
    </div>
  );
};

export default DerivativesDashboard;