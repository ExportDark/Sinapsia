package com.sinapsia.app.data

import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.OkHttpClient
import okhttp3.RequestBody.Companion.toRequestBody
import retrofit2.HttpException
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory
import java.util.concurrent.TimeUnit

class RemoteRepository(baseUrl: String) : SinapsiaRepository {
    private val api: SinapsiaApi = Retrofit.Builder()
        .baseUrl(normalizeBaseUrl(baseUrl))
        .client(
            OkHttpClient.Builder()
                .connectTimeout(10, TimeUnit.SECONDS)
                .readTimeout(90, TimeUnit.SECONDS) // /ask waits for the language model
                .build(),
        )
        .addConverterFactory(GsonConverterFactory.create())
        .build()
        .create(SinapsiaApi::class.java)

    override suspend fun uploadPdf(fileName: String, bytes: ByteArray, title: String?): Accepted {
        val pdf = "application/pdf".toMediaType()
        val part = MultipartBody.Part.createFormData("file", fileName, bytes.toRequestBody(pdf))
        val titlePart = title?.takeIf { it.isNotBlank() }?.toRequestBody("text/plain".toMediaType())
        return api.uploadPdf(part, titlePart)
    }

    override suspend fun uploadText(title: String?, text: String) = api.uploadText(TextIn(title, text))
    override suspend fun documents() = api.documents()
    override suspend fun document(id: String) = api.document(id)
    override suspend fun retryDocument(id: String) = api.retryDocument(id)
    override suspend fun deleteDocument(id: String) {
        val response = api.deleteDocument(id) // 204 has no body: Retrofit needs Response<Unit> to read it
        if (!response.isSuccessful) throw HttpException(response)
    }
    override suspend fun job(id: String) = api.job(id)
    override suspend fun graph(documentId: String?) = api.graph(documentId)
    override suspend fun node(id: String) = api.node(id)
    override suspend fun impact(nodeId: String, depth: Int, direction: String) = api.impact(nodeId, depth, direction)
    override suspend fun relation(id: String) = api.relation(id)
    override suspend fun setRelationStatus(id: String, status: String) = api.setRelationStatus(id, StatusIn(status))
    override suspend fun ask(question: String, documentId: String?) = api.ask(AskIn(question, documentId))
}

/** "192.168.1.70:8000" -> "http://192.168.1.70:8000/": Retrofit needs a scheme and a trailing slash. */
fun normalizeBaseUrl(raw: String): String {
    var url = raw.trim()
    if (!url.startsWith("http://") && !url.startsWith("https://")) url = "http://$url"
    return if (url.endsWith("/")) url else "$url/"
}
