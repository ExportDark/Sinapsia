package com.sinapsia.app.data

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.nio.file.Files

class ChatStoreTest {
    private val dir = Files.createTempDirectory("chats").toFile()

    @Test
    fun aConversationIsSavedPerScopeAndRestored() {
        val store = ChatStore(dir)
        val answer = ChatMessage("answer", "Se requiere el 80 % [Doc, p. 5]", listOf(ReferenceOut("d1", "Doc", 5, "c5", "80 %")), listOf("n1"))
        store.save("d1", listOf(ChatMessage("question", "¿Requisitos?"), answer))
        store.save(null, listOf(ChatMessage("question", "otra")))

        val restored = store.load("d1")
        assertEquals(2, restored.size)
        assertEquals("Doc", restored[1].references[0].document_title)
        assertEquals(listOf("n1"), restored[1].nodes)
        assertEquals(1, store.load(null).size)
        assertTrue(store.load("other").isEmpty())
    }

    @Test
    fun onlyTheLatestMessagesAreKeptAndClearDeletes() {
        val store = ChatStore(dir, limit = 3)
        store.save(null, (1..5).map { ChatMessage("question", "q$it") })
        assertEquals(listOf("q3", "q4", "q5"), store.load(null).map { it.text })
        store.clear(null)
        assertTrue(store.load(null).isEmpty())
    }

    @Test
    fun aDamagedFileIsAFreshConversation() {
        dir.mkdirs()
        java.io.File(dir, "global.json").writeText("{not json")
        assertTrue(ChatStore(dir).load(null).isEmpty())
    }

    @Test
    fun anOldFileWithMissingFieldsGetsItsDefaultsBack() {
        dir.mkdirs()
        java.io.File(dir, "global.json").writeText("""[{"kind":"answer","text":"Hola"},{"kind":"question","text":"¿Qué?"}]""")
        val restored = ChatStore(dir).load(null)
        assertEquals(2, restored.size)
        assertTrue(restored[0].references.isEmpty() && restored[0].nodes.isEmpty())
        assertTrue(restored[0].id.isNotBlank() && restored[0].id != restored[1].id)
    }
}
