import { useState } from 'react'
import axios from 'axios'

function App() {
  const [file, setFile] = useState(null)
  const [status, setStatus] = useState('idle') // idle | uploading | processing | success | error
  const [uploadProgress, setUploadProgress] = useState(0)
  const [result, setResult] = useState(null)
  const [error, setError] = useState(null)
  const [isDragging, setIsDragging] = useState(false)

  const validateAndSetFile = (selectedFile) => {
    if (!selectedFile) return

    // 前端校验：扩展名
    const ext = selectedFile.name.split('.').pop().toLowerCase()
    if (ext !== 'xlsx') {
      setError('仅支持 .xlsx 格式文件')
      setFile(null)
      return
    }

    // 前端校验：文件大小
    if (selectedFile.size > 10 * 1024 * 1024) {
      setError('文件大小超过限制，请上传 10MB 以内的文件')
      setFile(null)
      return
    }

    setFile(selectedFile)
    setError(null)
    setResult(null)
    setStatus('idle')
  }

  const handleFileChange = (e) => {
    validateAndSetFile(e.target.files[0])
  }

  const handleDragOver = (e) => {
    e.preventDefault()
    e.stopPropagation()
    setIsDragging(true)
  }

  const handleDragLeave = (e) => {
    e.preventDefault()
    e.stopPropagation()
    setIsDragging(false)
  }

  const handleDrop = (e) => {
    e.preventDefault()
    e.stopPropagation()
    setIsDragging(false)
    const droppedFile = e.dataTransfer.files[0]
    validateAndSetFile(droppedFile)
  }

  const handleProcess = async () => {
    if (!file) {
      setError('请先上传 Excel 文件')
      return
    }

    const formData = new FormData()
    formData.append('file', file)

    setStatus('uploading')
    setError(null)
    setResult(null)

    try {
      const response = await axios.post('/api/process-excel', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
        timeout: 30000,
        onUploadProgress: (progressEvent) => {
          const percent = Math.round((progressEvent.loaded * 100) / progressEvent.total)
          setUploadProgress(percent)
          if (percent >= 100) {
            setStatus('processing')
          }
        }
      })

      const data = response.data
      if (data.success) {
        setStatus('success')
        setResult({
          filename: file.name,
          totalQuantity: data.summary.total_quantity,
          weightedAvgPrice: data.summary.weighted_avg_price,
          abnormalCount: data.summary.abnormal_count,
          downloadUrl: data.download_url
        })
      } else {
        setStatus('error')
        setError(data.message || '处理失败，请重试')
      }
    } catch (err) {
      setStatus('error')
      if (err.code === 'ECONNABORTED' || err.message?.includes('timeout')) {
        setError('处理超时，请重试')
      } else if (err.response?.data?.message) {
        setError(err.response.data.message)
      } else {
        setError('处理失败，请重试')
      }
    }
  }

  const handleDownload = () => {
    if (result?.downloadUrl) {
      window.open(result.downloadUrl, '_blank')
    }
  }

  const isProcessing = status === 'uploading' || status === 'processing'

  return (
    <div className="app-container">
      <header className="app-header">
        <h1>电力交易 Excel 自动化助手</h1>
        <p className="app-description">快速处理成交记录、申报数据、时段汇总和加权均价</p>
      </header>

      <main className="app-main">
        <section className="template-info">
          <p>当前支持模板格式：<strong>日期 | 时段 | 电量 | 电价</strong></p>
        </section>

        <section className="upload-section">
          <div
            className={`upload-area ${isDragging ? 'dragging' : ''}`}
            onDragOver={handleDragOver}
            onDragLeave={handleDragLeave}
            onDrop={handleDrop}
          >
            <input
              type="file"
              accept=".xlsx"
              onChange={handleFileChange}
              id="file-input"
              className="file-input"
            />
            <label htmlFor="file-input" className="file-label">
              {file ? file.name : '点击选择或拖拽 Excel 文件到此处（仅支持 .xlsx，最大 10MB）'}
            </label>
          </div>

          <button
            className="process-btn"
            onClick={handleProcess}
            disabled={!file || isProcessing}
          >
            {isProcessing ? '处理中...' : '开始处理'}
          </button>

          {isProcessing && (
            <div className="progress-bar">
              <div className="progress-fill" style={{ width: `${uploadProgress}%` }}></div>
              <span className="progress-text">
                {status === 'uploading' ? `上传中 ${uploadProgress}%` : '处理中...'}
              </span>
            </div>
          )}
        </section>

        {error && (
          <section className="error-section">
            <p className="error-message">{error}</p>
          </section>
        )}

        {status === 'success' && result && (
          <section className="result-section">
            <h2>处理结果</h2>
            <div className="result-summary">
              <p><span>文件名：</span>{result.filename}</p>
              <p><span>总电量：</span>{result.totalQuantity} MWh</p>
              <p><span>整体加权均价：</span>{result.weightedAvgPrice} 元/MWh</p>
              <p><span>异常数据条数：</span>{result.abnormalCount}</p>
            </div>
            <button className="download-btn" onClick={handleDownload}>
              下载结果 Excel
            </button>
          </section>
        )}
      </main>
    </div>
  )
}

export default App
